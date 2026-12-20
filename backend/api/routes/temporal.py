"""
API routes for Temporal Explainer
"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, List
import sys
import pandas as pd
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.temporal_explainer import TemporalExplainer
from src.visualization.temporal_viz import create_evolution_chart, create_stability_heatmap
from api.services.model_service import ModelService
from api.services.data_service import DataService
from api.dependencies import get_current_active_user
from src.utils.concurrency import run_cpu_bound

router = APIRouter()

# Store temporal explainers by model_id
# Note: In production, this state should be externalized (e.g. Redis/DB)
temporal_explainers = {}


class TemporalTrackingRequest(BaseModel):
    model_id: str
    file_id: str
    sample_size: int = 100


@router.post("/track/{model_id}/{epoch}")
async def track_epoch(
    model_id: str, 
    epoch: int, 
    request: TemporalTrackingRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Track SHAP values at a data-fraction checkpoint (not a training epoch)
    """
    try:
        # Get model (verifies access)
        model_service = ModelService()
        builder = await model_service.get_model(model_id, user_id=current_user['id'])
        
        if not builder:
            raise HTTPException(404, "Model not found or access denied")
        
        # Get data (verify access)
        data_service = DataService()
        # Verify file access via metadata first
        metadata = await data_service.get_file_metadata(request.file_id, current_user['id'])
        if not metadata:
             raise HTTPException(404, "Data file not found or access denied")
             
        df = await data_service.get_data(request.file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "Data not found")
        
        # Sample data
        X_sample = df.sample(n=min(request.sample_size, len(df)), random_state=42)

        # Preprocess: select only the training feature columns and apply
        # label-encoding + scaling that was fitted during model training.
        # This resolves "could not convert string to float" errors caused by
        # categorical columns (e.g. ' Private') being passed raw to SHAP.
        if builder.feature_names:
            # Keep only the columns the model was trained on
            available_features = [f for f in builder.feature_names if f in X_sample.columns]
            X_sample = X_sample[available_features].copy()

        # Apply fitted encoders & scaler – returns a numeric numpy array
        X_numeric = await run_cpu_bound(builder.transform, X_sample)

        # Wrap back into a DataFrame so feature names survive into SHAP output
        feature_cols = (builder.feature_names or X_sample.columns.tolist())
        feature_cols = [f for f in feature_cols if f in X_sample.columns]
        X_sample_processed = pd.DataFrame(X_numeric, columns=feature_cols[:X_numeric.shape[1]])

        # Reuse the persisted explainer when one exists - creating a fresh
        # instance on a cache miss silently discarded every epoch tracked
        # before the last restart (and clobbered it on the next save).
        explainer = _get_explainer(model_id)
        if explainer is None:
            explainer = TemporalExplainer()
        temporal_explainers[model_id] = explainer

        # SHAP over the sample is CPU-bound - keep it off the event loop
        epoch_data = await run_cpu_bound(
            explainer.track_epoch,
            builder.model,
            X_sample_processed,
            epoch,
            explainer_type='tree',
        )

        # Persist so the next pod / restart sees this epoch
        try:
            storage_dir = Path("models/temporal")
            storage_dir.mkdir(parents=True, exist_ok=True)
            import joblib
            joblib.dump(explainer, storage_dir / f"{model_id}.joblib")
        except Exception as persist_error:
            print(f"Warning: could not persist temporal explainer {model_id}: {persist_error}")
        
        # Store in database (optional - implement if needed)
        # _store_shap_history(model_id, epoch_data)

        # Persist explainer to disk so GET endpoints can read it
        import joblib
        temporal_dir = Path("models/temporal")
        temporal_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(explainer, temporal_dir / f"{model_id}.joblib")

        return JSONResponse(content=epoch_data)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error tracking epoch: {str(e)}")


@router.get("/evolution/{model_id}")
async def get_evolution_summary(model_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get summary of model evolution
    """
    try:
        # Verify model access
        model_service = ModelService()
        if not await model_service.get_model(model_id, user_id=current_user['id']):
             raise HTTPException(404, "Model not found or access denied")

        # Get or load explainer
        explainer = _get_explainer(model_id)
        if not explainer:
            raise HTTPException(404, "No temporal tracking data for this model")
        
        summary = explainer.get_evolution_summary()
        
        # Add Visualization
        if 'history' in summary:
            summary['visualization'] = create_evolution_chart(summary['history'])

        return JSONResponse(content=summary)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting evolution summary: {str(e)}")


@router.get("/critical-moments/{model_id}")
async def get_critical_moments(model_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get critical moments when model changed behavior
    """
    try:
        model_service = ModelService()
        if not await model_service.get_model(model_id, user_id=current_user['id']):
             raise HTTPException(404, "Model not found or access denied")

        # Get or load explainer
        explainer = _get_explainer(model_id)
        if not explainer:
            raise HTTPException(404, "No temporal tracking data for this model")
        
        return JSONResponse(content={
            'critical_moments': explainer.critical_moments,
            'count': len(explainer.critical_moments)
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting critical moments: {str(e)}")


@router.get("/consistency/{model_id}")
async def get_explanation_consistency(model_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get explanation consistency score
    """
    try:
        model_service = ModelService()
        if not await model_service.get_model(model_id, user_id=current_user['id']):
             raise HTTPException(404, "Model not found or access denied")

        # Get or load explainer
        explainer = _get_explainer(model_id)
        if not explainer:
            raise HTTPException(404, "No temporal tracking data for this model")
        
        consistency = explainer.get_consistency_score()
        
        # Interpret score
        if consistency >= 0.8:
            interpretation = "Excellent - Very consistent explanations"
        elif consistency >= 0.6:
            interpretation = "Good - Reasonably consistent"
        elif consistency >= 0.4:
            interpretation = "Fair - Some inconsistency"
        else:
            interpretation = "Poor - Highly inconsistent explanations"
        
        return JSONResponse(content={
            'consistency_score': consistency,
            'interpretation': interpretation,
            'total_epochs': len(explainer.shap_history)
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting consistency: {str(e)}")


def _get_explainer(model_id: str) -> Optional[TemporalExplainer]:
    """Helper to get explainer from cache or disk"""
    if model_id in temporal_explainers:
        return temporal_explainers[model_id]
    
    # Try loading from disk
    import joblib
    storage_path = Path("models/temporal") / f"{model_id}.joblib"
    if storage_path.exists():
        try:
            explainer = joblib.load(storage_path)
            temporal_explainers[model_id] = explainer
            return explainer
        except HTTPException:
            raise
        except Exception as e:
            print(f"Error loading temporal explainer {model_id}: {e}")
    
    return None