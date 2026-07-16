"""
Model training and prediction endpoints
"""

from api.dependencies import get_current_active_user
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import sys
from pathlib import Path
import numpy as np

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.explainable_model_builder import ExplainableModelBuilder
from api.services.data_service import DataService
from api.services.model_service import ModelService
from api.services.audit_service import audit_service
from src.utils.serialization import to_json_serializable

router = APIRouter()
data_service = DataService()
model_service = ModelService()


class TrainRequest(BaseModel):
    file_id: str
    target_column: str
    feature_columns: Optional[List[str]] = None
    test_size: float = 0.2
    model_preference: Optional[str] = None
    enable_temporal: bool = False


class PredictRequest(BaseModel):
    model_id: str
    features: Dict[str, Any]


@router.post("/train")
async def train_model(
    request: TrainRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Train explainable model
    """
    try:
        # Validate file ownership
        metadata = await data_service.get_file_metadata(request.file_id, current_user['id'])
        if not metadata:
            raise HTTPException(404, "File not found or access denied")
        
        project_id = metadata['project_id']
        
        df = await data_service.get_data(request.file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        # Validate target column
        if request.target_column not in df.columns:
            raise HTTPException(400, f"Target column '{request.target_column}' not found")
        
        # Prepare data
        if request.feature_columns:
            # Validate feature columns
            invalid_cols = [col for col in request.feature_columns if col not in df.columns]
            if invalid_cols:
                raise HTTPException(400, f"Feature columns not found: {invalid_cols}")
            X = df[request.feature_columns]
        else:
            X = df.drop(columns=[request.target_column])
        
        y = df[request.target_column]
        
        # Remove rows with missing target
        valid_idx = ~y.isna()
        X = X[valid_idx]
        y = y[valid_idx]
        
        # Check if we have enough data
        if len(X) < 10:
            raise HTTPException(400, "Not enough data. Need at least 10 samples.")
        
        # Build model
        builder = ExplainableModelBuilder()
        results = builder.auto_build(
            X, y,
            test_size=request.test_size,
            model_preference=request.model_preference
        )
        
        # Store model
        model_id = await model_service.store_model(
            builder, 
            results,
            project_id=project_id,
            user_id=current_user['id']
        )
        
        # Initialize Temporal Tracking if requested
        if request.enable_temporal:
            try:
                from api.routes.temporal import temporal_explainers, TemporalExplainer
                explainer = TemporalExplainer()
                
                # Simulate training epochs by training on data increments
                # This demonstrates the "Temporal Evolution" feature for the demo
                import pandas as pd
                import numpy as np
                increments = [0.2, 0.4, 0.6, 0.8, 1.0]
                
                # Shuffle to ensure all target classes are present in early increments
                shuffle_idx = np.random.RandomState(42).permutation(len(X))
                X_shuf = X.iloc[shuffle_idx]
                y_shuf = y.iloc[shuffle_idx]
                
                for i, pct in enumerate(increments):
                    subset_size = int(len(X) * pct)
                    X_raw_subset = X_shuf.iloc[:subset_size]
                    y_raw_subset = y_shuf.iloc[:subset_size]
                    
                    # Preprocess subset using builder's FITTED encoders/scalers
                    X_subset_proc = builder.transform(X_raw_subset)
                    y_subset_proc = builder.transform_target(y_raw_subset)
                    
                    # Convert to DataFrame for Explainer (needs feature names)
                    X_subset_df = pd.DataFrame(X_subset_proc, columns=builder.feature_names)
                    
                    # Clone model and re-train on subset
                    from sklearn.base import clone
                    temp_model = clone(builder.model)
                    temp_model.fit(X_subset_proc, y_subset_proc)
                    
                    # Track this "epoch"
                    explainer.track_model_state(temp_model, X_subset_df, i + 1)
                
                temporal_explainers[model_id] = explainer
                
                # Persistence: Save to disk
                import joblib
                storage_dir = Path("models/temporal")
                storage_dir.mkdir(parents=True, exist_ok=True)
                joblib.dump(explainer, storage_dir / f"{model_id}.joblib")
                print(f"✓ Saved temporal tracking data for model {model_id}")
            except Exception as te:
                print(f"Warning: Temporal tracking failed: {te}")
        
        # Log to TrustAuditor
        auditor = audit_service.get_or_create_auditor(project_id)
        
        # Correctly extract feature names (they are keys in the importance dict)
        feat_importance_dict = results["explanations"]["feature_importance"]
        feature_names = list(feat_importance_dict.keys())
        
        auditor.log_model_training(
            model_type=results["model_type"],
            hyperparameters={}, # Expand if available
            training_data_hash=request.file_id, 
            performance_metrics=to_json_serializable(results["performance"]),
            feature_names=feature_names
        )
        
        # Prepare response (convert to JSON serializable)
        response = {
            "model_id": model_id,
            "model_type": results["model_type"],
            "problem_type": results["problem_type"],
            "performance": to_json_serializable(results["performance"]),
            "feature_importance": to_json_serializable(feat_importance_dict),
            "feature_columns": builder.feature_names or [],
            "target_column": request.target_column,
            "summary": results["summary"]
        }

        # Also persist feature_columns into DB via a direct update so get_model_info returns them
        try:
            import json as _json
            from sqlalchemy import text as _text
            async with model_service.db.get_session() as _sess:
                await _sess.execute(_text(
                    "UPDATE models SET feature_columns = :fc, target_column = :tc WHERE model_id = :mid"
                ), {"fc": _json.dumps(builder.feature_names or []), "tc": request.target_column, "mid": model_id})
                await _sess.commit()
        except Exception as _e:
            print(f"Warning: could not update feature_columns in DB: {_e}")
        
        return JSONResponse(content=response)
    
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Error training model: {str(e)}")


@router.post("/predict")
async def predict(
    request: PredictRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Make prediction with explanation
    """
    try:
        builder = await model_service.get_model(request.model_id, user_id=current_user['id'])
        
        if builder is None:
            raise HTTPException(404, "Model not found")
        
        # Prepare input
        import pandas as pd
        X_new = pd.DataFrame([request.features])
        
        # Make prediction with explanation
        explanation = builder.explain_prediction(X_new, detailed=True)
        
        # Convert to JSON serializable
        explanation_json = to_json_serializable(explanation)
        
        # Log to TrustAuditor
        # Need project_id - fetch from model_id
        model_info = await model_service.get_model_info(request.model_id)
        if model_info:
            auditor = audit_service.get_or_create_auditor(model_info['project_id'])
            auditor.log_prediction(
                model_hash=request.model_id,
                input_data=request.features,
                prediction=explanation['prediction'],
                confidence=explanation.get('confidence'),
                explanation=explanation_json
            )
        
        return JSONResponse(content=explanation_json)
    
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Error making prediction: {str(e)}")


@router.get("/models")
async def list_models(
    current_user: dict = Depends(get_current_active_user),
    project_id: str = None
):
    """
    List all trained models
    """
    try:
        models = await model_service.list_models(user_id=current_user['id'], project_id=project_id)
        return JSONResponse(content={"models": models})
    except Exception as e:
        raise HTTPException(500, f"Error listing models: {str(e)}")


@router.get("/model/{model_id}")
async def get_model_info(model_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get detailed model information
    """
    try:
        model_info = await model_service.get_model_info(model_id)

        if model_info is None:
            raise HTTPException(404, "Model not found")

        # Augment with live feature_names from builder (most accurate)
        builder = await model_service.get_model(model_id, user_id=current_user['id'])
        if builder and builder.feature_names:
            model_info['feature_columns'] = builder.feature_names
            model_info['target_column'] = builder.target_name or model_info.get('target_column', '')

        return JSONResponse(content=model_info)

    except Exception as e:
        raise HTTPException(500, f"Error getting model info: {str(e)}")

