"""
Exploratory Data Analysis endpoints
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional
import sys
from pathlib import Path
import numpy as np

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.smart_eda_engine import SmartEDAEngine
from api.services.data_service import DataService
from api.services.audit_service import audit_service
from api.dependencies import get_current_active_user
from fastapi import APIRouter, HTTPException, Query, Depends

router = APIRouter()
data_service = DataService()


@router.get("/analyze/{file_id}")
async def analyze_data(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Run automated EDA and generate insights
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        # Run EDA
        eda_engine = SmartEDAEngine(df)
        results = eda_engine.auto_analyze()
        
        # Convert to JSON-serializable format
        results_json = {
            "summary": convert_to_serializable(results.get("summary", {})),
            "patterns": convert_to_serializable(results.get("patterns", [])),
            "correlations": convert_to_serializable(results.get("correlations", [])),
            "anomalies": convert_to_serializable(results.get("anomalies", [])),
            "drivers": convert_to_serializable(results.get("drivers")),
            "time_patterns": convert_to_serializable(results.get("time_patterns")),
            "insights": results.get("insights", [])
        }
        
        # Log to TrustAuditor
        metadata = await data_service.get_file_metadata(file_id, current_user['id'])
        if metadata:
            auditor = audit_service.get_or_create_auditor(metadata['project_id'])
            auditor.log_user_decision(
                decision_type="EDA_ANALYSIS",
                description=f"Performed automated EDA on dataset {file_id}",
                rationale="Automated insight generation"
            )
        
        return JSONResponse(content=results_json)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error analyzing data: {str(e)}")


@router.post("/question/{file_id}")
async def ask_question(file_id: str, question: str = Query(...), current_user: dict = Depends(get_current_active_user)):
    """
    Ask natural language question about data
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        if not question or len(question.strip()) == 0:
            raise HTTPException(400, "Question cannot be empty")
        
        # Process question
        eda_engine = SmartEDAEngine(df)
        answer = await eda_engine.ask_question(question)
        
        return JSONResponse(content={"answer": answer})
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error processing question: {str(e)}")


@router.get("/visualizations/{file_id}")
async def get_visualizations(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get data prepared for visualizations
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        # Get numeric columns for distributions
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
        
        # Correlation matrix — replace NaN (zero-variance cols) with None
        correlation_data = None
        if len(numeric_cols) >= 2:
            corr_matrix = df[numeric_cols].corr()
            corr_values = [
                [None if (v != v) else float(v) for v in row]   # nan != nan is True
                for row in corr_matrix.values.tolist()
            ]
            correlation_data = {
                "columns": corr_matrix.columns.tolist(),
                "values": corr_values
            }

        # Distributions (sample for performance)
        distributions = {}
        for col in numeric_cols[:5]:
            try:
                series = df[col].dropna()
                if len(df) > 10000:
                    series = series.sample(n=10000, random_state=42)
                # Cast to plain Python float; drop any remaining NaN/inf
                distributions[col] = [
                    float(v) for v in series.tolist()
                    if v == v and v not in (float('inf'), float('-inf'))
                ]
            except HTTPException:
                raise
            except Exception:
                distributions[col] = []

        # Categorical distributions
        cat_cols = df.select_dtypes(include=['object', 'category']).columns.tolist()
        categorical_distributions = {}
        for col in cat_cols[:3]:
            try:
                value_counts = df[col].value_counts().head(10)
                categorical_distributions[col] = {
                    "labels": [str(x) for x in value_counts.index.tolist()],
                    "values": [int(x) for x in value_counts.values.tolist()]
                }
            except HTTPException:
                raise
            except Exception:
                categorical_distributions[col] = {"labels": [], "values": []}

        return JSONResponse(content={
            "correlation": correlation_data,
            "distributions": distributions,
            "categorical_distributions": categorical_distributions
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting visualizations: {str(e)}")


@router.get("/patterns/{file_id}")
async def get_patterns(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get detected patterns in data
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        eda_engine = SmartEDAEngine(df)
        results = eda_engine.auto_analyze()
        
        patterns = convert_to_serializable(results.get("patterns", []))
        
        return JSONResponse(content={"patterns": patterns})
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting patterns: {str(e)}")


def convert_to_serializable(obj):
    """Convert complex types to JSON serializable"""
    import numpy as np
    import pandas as pd
    
    if isinstance(obj, dict):
        return {k: convert_to_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_serializable(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_to_serializable(item) for item in obj)
    elif isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, pd.Series):
        return obj.tolist()
    elif pd.isna(obj):
        return None
    elif obj is None:
        return None
    else:
        return obj