"""
Model training and prediction endpoints
"""

from api.dependencies import get_current_active_user
from src.utils.concurrency import run_cpu_bound

import io
import logging
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path as _Path
from fastapi import APIRouter, HTTPException, Depends, Response
from fastapi.responses import JSONResponse
import pandas as pd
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

logger = logging.getLogger(__name__)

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
        
        # Build model off the event loop - auto_build is CPU-bound and can run
        # for minutes; inline it would freeze every other user's request.
        builder = ExplainableModelBuilder()
        results = await run_cpu_bound(
            builder.auto_build,
            X, y,
            test_size=request.test_size,
            model_preference=request.model_preference,
        )
        
        # Store model
        model_id = await model_service.store_model(
            builder, 
            results,
            project_id=project_id,
            user_id=current_user['id']
        )
        
        # Initialize Temporal Tracking if requested. The outcome is reported in
        # the response so a failure is visible instead of silently empty.
        temporal_status = {"requested": bool(request.enable_temporal), "checkpoints_tracked": 0, "error": None}
        if request.enable_temporal:
            try:
                from api.routes.temporal import temporal_explainers, TemporalExplainer
                explainer = TemporalExplainer()
                
                # Data-fraction checkpoints: refit on 20/40/.../100% of the training rows (not epochs)
                # This demonstrates the "Temporal Evolution" feature for the demo
                import pandas as pd
                import numpy as np
                increments = [0.2, 0.4, 0.6, 0.8, 1.0]
                
                # Shuffle to ensure all target classes are present in early increments
                shuffle_idx = np.random.RandomState(42).permutation(len(X))
                X_shuf = X.iloc[shuffle_idx]
                y_shuf = y.iloc[shuffle_idx]
                
                from sklearn.base import clone

                def _track_checkpoints():
                    """Refit on growing subsets and record SHAP at each checkpoint.

                    Runs as one unit on a worker thread - five sequential refits
                    plus SHAP would otherwise block the loop for the whole run.
                    """
                    tracked = 0
                    for i, pct in enumerate(increments):
                        subset_size = int(len(X) * pct)
                        X_raw_subset = X_shuf.iloc[:subset_size]
                        y_raw_subset = y_shuf.iloc[:subset_size]

                        # Preprocess subset using builder's FITTED encoders/scalers
                        X_subset_proc = builder.transform(X_raw_subset)
                        y_subset_proc = builder.transform_target(y_raw_subset)

                        # Explainer needs feature names
                        X_subset_df = pd.DataFrame(X_subset_proc, columns=builder.feature_names)

                        temp_model = clone(builder.model)
                        temp_model.fit(X_subset_proc, y_subset_proc)

                        record = explainer.track_epoch(temp_model, X_subset_df, i + 1, explainer_type='tree')
                        if 'error' in record:
                            raise RuntimeError(f"checkpoint {i + 1}: {record['error']}")
                        tracked += 1
                    return tracked

                temporal_status["checkpoints_tracked"] = await run_cpu_bound(_track_checkpoints)
                
                temporal_explainers[model_id] = explainer
                
                # Persistence: Save to disk
                import joblib
                storage_dir = Path("models/temporal")
                storage_dir.mkdir(parents=True, exist_ok=True)
                joblib.dump(explainer, storage_dir / f"{model_id}.joblib")
                print(f"✓ Saved temporal tracking data for model {model_id}")
            except HTTPException:
                raise
            except Exception as te:
                logger.warning("Temporal tracking failed for model %s: %s", model_id, te)
                temporal_status["error"] = "Temporal tracking failed; the model itself was trained."
        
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
            "summary": results["summary"],
            "temporal_tracking": temporal_status,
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
        except HTTPException:
            raise
        except Exception as _e:
            print(f"Warning: could not update feature_columns in DB: {_e}")
        
        return JSONResponse(content=response)
    
    except ValueError as e:
        raise HTTPException(400, str(e))
    except HTTPException:
        raise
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
        
        # SHAP is CPU-bound - keep it off the event loop
        explanation = await run_cpu_bound(builder.explain_prediction, X_new, detailed=True)
        
        # Convert to JSON serializable
        explanation_json = to_json_serializable(explanation)
        
        # Log to TrustAuditor
        # Need project_id - fetch from model_id
        model_info = await model_service.get_model_info(request.model_id, user_id=current_user['id'])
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
    except HTTPException:
        raise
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
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error listing models: {str(e)}")


@router.get("/model/{model_id}")
async def get_model_info(model_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get detailed model information
    """
    try:
        model_info = await model_service.get_model_info(model_id, user_id=current_user['id'])

        if model_info is None:
            raise HTTPException(404, "Model not found")

        # Augment with live feature_names from builder (most accurate)
        builder = await model_service.get_model(model_id, user_id=current_user['id'])
        if builder and builder.feature_names:
            model_info['feature_columns'] = builder.feature_names
            model_info['target_column'] = builder.target_name or model_info.get('target_column', '')

        return JSONResponse(content=model_info)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting model info: {str(e)}")


# ── Export ──────────────────────────────────────────────────────────────

_PREDICT_SCRIPT = """\
\"\"\"
Score new rows with an exported Trustara model.

    pip install -r requirements.txt
    python predict.py your_data.csv

Everything here is plain scikit-learn. The bundle deliberately does NOT
pickle Trustara's own classes: unpickling a custom class requires that class
to be importable, so such a file only loads inside the platform that made it.
What travels instead is the fitted estimator plus the fitted encoders,
imputation medians and scaler, and this script re-applies them in the same
order training did.
\"\"\"
import sys
import joblib
import numpy as np
import pandas as pd

MODEL_FILE = "model.joblib"
PREP_FILE = "preprocessing.joblib"


def transform(df: pd.DataFrame, prep: dict) -> np.ndarray:
    \"\"\"Mirror of the preprocessing applied at training time.\"\"\"
    X = df[prep["feature_names"]].copy()

    # Datetime and timedelta columns become numeric, as at training time
    for col in list(X.columns):
        kind = X[col].dtype.kind
        if kind == "M":
            X[col] = X[col].astype("int64").astype(float) / 1e9
        elif kind == "m":
            X[col] = X[col].dt.total_seconds()

    # Categorical columns, using the encoders fitted on the training data.
    # Missing or never-seen categories fall back to the training mode, exactly
    # as the platform does, rather than crashing mid-batch.
    modes = prep.get("modes", {})
    for col, encoder in prep["label_encoders"].items():
        if col in X.columns:
            known = set(encoder.classes_)
            fallback = modes.get(col, encoder.classes_[0])
            if fallback not in known:
                fallback = encoder.classes_[0]
            values = X[col].where(X[col].notna(), fallback).astype(str)
            unseen = int((~values.isin(known)).sum())
            X[col] = encoder.transform(values.where(values.isin(known), fallback))
            if unseen:
                print(f"warning: {unseen} unseen value(s) in '{col}' mapped to '{fallback}'")

    # Missing numerics take the training median, not this batch's median —
    # using the batch's would make a prediction depend on its neighbours.
    for col, median in prep["medians"].items():
        if col in X.columns:
            X[col] = X[col].fillna(median)

    values = X.to_numpy(dtype=float)
    if prep.get("scaler") is not None:
        return prep["scaler"].transform(values)
    return values


def main(csv_path: str) -> None:
    model = joblib.load(MODEL_FILE)
    prep = joblib.load(PREP_FILE)

    df = pd.read_csv(csv_path)

    missing = [c for c in prep["feature_names"] if c not in df.columns]
    if missing:
        raise SystemExit(f"Input is missing required columns: {missing}")

    predictions = model.predict(transform(df, prep))

    # Map encoded classes back to the labels the training data used
    target_encoder = prep.get("target_encoder")
    if target_encoder is not None:
        predictions = target_encoder.inverse_transform(predictions)

    df["prediction"] = predictions

    if hasattr(model, "predict_proba"):
        try:
            proba = model.predict_proba(transform(df.drop(columns=["prediction"]), prep))
            df["confidence"] = proba.max(axis=1).round(4)
        except Exception:
            pass

    out = "predictions.csv"
    df.to_csv(out, index=False)
    print(f"Wrote {len(df)} predictions to {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python predict.py <input.csv>")
    main(sys.argv[1])
"""


def _model_card(info: dict, builder) -> str:
    """Human-readable card shipped alongside the binary."""
    perf = info.get("performance") or {}
    if not isinstance(perf, dict):
        perf = {}
    metrics = "\n".join(
        f"| {k} | {v:.4f} |" if isinstance(v, (int, float)) else f"| {k} | {v} |"
        for k, v in perf.items()
    ) or "| — | no metrics recorded |"

    features = builder.feature_names or []
    feature_list = "\n".join(f"{i + 1}. `{f}`" for i, f in enumerate(features)) or "_not recorded_"

    return f"""# Model card — {info.get('model_type', 'model')}

**Model ID** `{info.get('model_id')}`
**Task** {info.get('problem_type', 'unknown')}
**Target** `{info.get('target_column') or builder.target_name or 'unknown'}`
**Exported** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}

## Performance

| Metric | Value |
| --- | --- |
{metrics}

Measured on the held-out test split at training time. These figures do not
describe performance on data from a different distribution.

## Input features ({len(features)})

{feature_list}

Column names must match; order does not, since `predict.py` selects by name.
Missing columns cause a clear failure rather than a silently wrong score.

## Contents

| File | Purpose |
| --- | --- |
| `model.joblib` | The fitted scikit-learn estimator |
| `preprocessing.joblib` | Fitted encoders, medians and scaler |
| `predict.py` | Scoring script that re-applies the preprocessing |
| `metadata.json` | The same details, machine-readable |
| `requirements.txt` | Versions this model was built against |

This bundle contains **no Trustara classes**, only standard scikit-learn
objects, so it loads anywhere those versions are installed.

## Intended use and limits

- Re-check fairness on your own population; training-time results do not transfer
- Watch for drift and re-score against a baseline periodically
- Unpickling executes code — only load a bundle you trust
- Categories absent from training are mapped to the most frequent training category, and
  `predict.py` prints a warning when that happens

## Usage

```bash
pip install -r requirements.txt
python predict.py your_data.csv
```
"""


@router.get("/export/{model_id}")
async def export_model(
    model_id: str,
    current_user: dict = Depends(get_current_active_user),
):
    """
    Download a trained model as a portable bundle.

    Exports the raw estimator and the fitted preprocessing separately rather
    than pickling the internal builder. A pickle of a custom class can only be
    loaded where that class is importable, which would make the export useless
    outside this platform — the one thing an export has to do.
    """
    builder = await model_service.get_model(model_id, user_id=current_user['id'])
    if builder is None:
        raise HTTPException(404, "Model not found or access denied")

    info = await model_service.get_model_info(model_id, user_id=current_user['id'])
    if info is None:
        raise HTTPException(404, "Model not found or access denied")

    if getattr(builder, "model", None) is None:
        raise HTTPException(409, "This model has no fitted estimator to export")

    try:
        import sklearn
        sklearn_version = sklearn.__version__
    except Exception:
        sklearn_version = "unknown"

    import joblib as _joblib
    joblib_version = getattr(_joblib, "__version__", "unknown")

    try:
        import numpy as _np
        numpy_version = _np.__version__
    except Exception:
        numpy_version = "unknown"

    performance = info.get("performance")
    if not isinstance(performance, dict):
        performance = {}

    metadata = {
        "model_id": model_id,
        "model_type": info.get("model_type"),
        "problem_type": info.get("problem_type"),
        "target_column": info.get("target_column") or builder.target_name,
        "feature_columns": builder.feature_names or [],
        "performance": performance,
        "trained_at": str(info.get("created_at") or ""),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_by": current_user["email"],
        "library_versions": {
            "scikit-learn": sklearn_version,
            "joblib": joblib_version,
            "numpy": numpy_version,
            "pandas": pd.__version__,
        },
    }

    requirements = (
        f"scikit-learn=={sklearn_version}\n"
        f"joblib=={joblib_version}\n"
        f"numpy=={numpy_version}\n"
        f"pandas=={pd.__version__}\n"
    )

    preprocessing = {
        "feature_names": builder.feature_names or [],
        "label_encoders": getattr(builder, "label_encoders", {}) or {},
        "medians": dict(getattr(builder, "_medians", {}) or {}),
        "modes": dict(getattr(builder, "_cat_modes", {}) or {}),
        "scaler": getattr(builder, "scaler", None),
        "target_encoder": getattr(builder, "label_encoder", None)
        if info.get("problem_type") == "classification" else None,
    }

    card = _model_card(info, builder)

    def _build_zip() -> bytes:
        model_buf = io.BytesIO()
        _joblib.dump(builder.model, model_buf)

        prep_buf = io.BytesIO()
        _joblib.dump(preprocessing, prep_buf)

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr("model.joblib", model_buf.getvalue())
            bundle.writestr("preprocessing.joblib", prep_buf.getvalue())
            bundle.writestr("predict.py", _PREDICT_SCRIPT)
            bundle.writestr("MODEL_CARD.md", card)
            bundle.writestr("metadata.json", json.dumps(metadata, indent=2, default=str))
            bundle.writestr("requirements.txt", requirements)
        return buffer.getvalue()

    # Pickling and compressing are blocking work
    payload = await run_cpu_bound(_build_zip)

    label = str(info.get("model_type") or "model").lower().replace(" ", "_")
    filename = f"trustara_{label}_{model_id}.zip"

    auditor = audit_service.get_or_create_auditor(info["project_id"])
    auditor.log_user_decision(
        decision_type="MODEL_EXPORT",
        description=f"Exported model {model_id} ({info.get('model_type')})",
        rationale=f"Downloaded by {current_user['email']}",
    )

    return Response(
        content=payload,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(payload)),
        },
    )
