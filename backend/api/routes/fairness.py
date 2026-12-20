"""
API routes for Fairness-Aware Feature Engineering
"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional
import sys
import pandas as pd
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from src.preprocessing.bias_detector import BiasDetector
from api.services.data_service import DataService
from api.services.model_service import ModelService
from api.dependencies import get_current_active_user
from src.utils.concurrency import run_cpu_bound

router = APIRouter()


class FairnessAnalysisRequest(BaseModel):
    file_id: str
    target_column: str
    sensitive_attribute: str
    features_to_analyze: Optional[List[str]] = None


class FeatureSelectionRequest(BaseModel):
    file_id: str
    target_column: str
    sensitive_attribute: str
    max_bias_threshold: float = 0.3
    min_utility_threshold: float = 0.1


class CounterfactualRequest(BaseModel):
    model_id: str
    file_id: str
    sensitive_attribute: str
    sample_size: int = 100


@router.post("/analyze-features")
async def analyze_feature_fairness(
    request: FairnessAnalysisRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Analyze fairness of individual features
    """
    try:
        # Get data
        data_service = DataService()
        
        # Verify access
        metadata = await data_service.get_file_metadata(request.file_id, current_user['id'])
        if not metadata:
             raise HTTPException(404, "Data file not found or access denied")
             
        df = await data_service.get_data(request.file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "Data not found")
        
        # Validate columns
        required_cols = [request.target_column, request.sensitive_attribute]
        missing_cols = [c for c in required_cols if c not in df.columns]
        
        if missing_cols:
            raise HTTPException(400, f"Missing columns: {missing_cols}")
        
        # Create engineer
        engineer = FairFeatureEngineer()
        
        # Analyze features
        features_to_analyze = request.features_to_analyze or [
            c for c in df.columns
            if c not in required_cols
        ]
        
        results = []
        for feature in features_to_analyze:
            result = await run_cpu_bound(
                engineer.analyze_feature_fairness,
                df,
                feature,
                request.target_column,
                request.sensitive_attribute
            )
            results.append(result)
        
        return JSONResponse(content={
            'total_analyzed': len(results),
            'features': results,
            'high_bias_features': [
                f['feature'] for f in results
                if f.get('bias_amplification', 0) > 0.3
            ]
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error analyzing features: {str(e)}")


@router.post("/select-fair-features")
async def select_fair_features(
    request: FeatureSelectionRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Select features using Pareto optimization
    """
    try:
        # Get data
        data_service = DataService()
        
        # Verify access
        metadata = await data_service.get_file_metadata(request.file_id, current_user['id'])
        if not metadata:
             raise HTTPException(404, "Data file not found or access denied")

        df = await data_service.get_data(request.file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "Data not found")
        
        # Validate columns
        if request.target_column not in df.columns:
            raise HTTPException(400, f"Target column not found: {request.target_column}")
        
        if request.sensitive_attribute not in df.columns:
            raise HTTPException(400, f"Sensitive attribute not found: {request.sensitive_attribute}")
        
        # Create engineer
        engineer = FairFeatureEngineer()
        
        # Select features
        selection_result = await run_cpu_bound(
            engineer.select_fair_features,
            df,
            request.target_column,
            request.sensitive_attribute,
            request.max_bias_threshold,
            request.min_utility_threshold
        )
        
        return JSONResponse(content=selection_result)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error selecting features: {str(e)}")


@router.post("/counterfactual-fairness")
async def check_counterfactual_fairness(
    request: CounterfactualRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Check counterfactual fairness of trained model
    """
    try:
        # Get model (verify access)
        model_service = ModelService()
        builder = await model_service.get_model(request.model_id, user_id=current_user['id'])
        
        if not builder:
            raise HTTPException(404, "Model not found or access denied")
        
        # Get data (verify access)
        data_service = DataService()
        
        metadata = await data_service.get_file_metadata(request.file_id, current_user['id'])
        if not metadata:
             raise HTTPException(404, "Data file not found or access denied")

        df = await data_service.get_data(request.file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "Data not found")
        
        # Validate sensitive attribute
        if request.sensitive_attribute not in df.columns:
            raise HTTPException(400, f"Sensitive attribute not found: {request.sensitive_attribute}")
        
        # Create engineer and check counterfactual fairness
        # Pass the full builder (not builder.model) so preprocessing is available
        engineer = FairFeatureEngineer()
        
        result = await run_cpu_bound(
            engineer.check_counterfactual_fairness,
            builder,   # full builder — has .transform() + .model
            df,
            request.sensitive_attribute,
            request.sample_size
        )
        
        return JSONResponse(content=result)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error checking counterfactual fairness: {str(e)}")


@router.get("/fairness-report/{file_id}")
async def get_fairness_report(
    file_id: str, 
    target: str, 
    sensitive_attr: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Get comprehensive fairness report
    """
    try:
        # Get data
        data_service = DataService()
        
        # Verify access
        metadata = await data_service.get_file_metadata(file_id, current_user['id'])
        if not metadata:
             raise HTTPException(404, "Data file not found or access denied")

        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "Data not found")
        
        # Create engineer and run analysis
        engineer = FairFeatureEngineer()
        
        # Analyze all features (both numeric and categorical)
        numeric_features = [
            c for c in df.columns
            if c not in [target, sensitive_attr]
        ]
        
        def _build_report():
            # One pass over every feature plus report rendering - all CPU-bound,
            # so it runs as a single unit on a worker thread.
            for feature in numeric_features:
                engineer.analyze_feature_fairness(df, feature, target, sensitive_attr)
            return engineer.generate_fair_features_report()

        report_text = await run_cpu_bound(_build_report)
        
        return JSONResponse(content={
            'report': report_text,
            'feature_scores': engineer.feature_scores,
            'pareto_frontier': engineer.pareto_frontier
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error generating fairness report: {str(e)}")
@router.post("/detect-bias")
async def detect_bias(
    file_id: str,
    target_column: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Detect bias in dataset using BiasDetector
    """
    try:
        data_service = DataService()

        metadata = await data_service.get_file_metadata(file_id, current_user['id'])
        if not metadata:
            raise HTTPException(404, "Data file not found or access denied")

        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "Data not found")
            
        if target_column not in df.columns:
            raise HTTPException(400, f"Target column '{target_column}' not found in dataset")
        
        detector = BiasDetector()
        imbalance = detector.check_class_imbalance(df, target_column)
        
        return JSONResponse(content=imbalance)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error detecting bias: {str(e)}")
