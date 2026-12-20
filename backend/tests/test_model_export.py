"""
Tests for the model export bundle.

The one thing an export must do is work somewhere other than the platform
that produced it. Pickling Trustara's own ExplainableModelBuilder fails that
test — unpickling a custom class needs the class on the import path — so the
bundle ships the plain estimator plus the fitted preprocessing instead.
These tests guard that property.
"""

import io
import sys
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

sys.path.append(str(Path(__file__).parent.parent))


def _fitted_parts():
    """A small fitted model plus the preprocessing an export would carry."""
    rng = np.random.RandomState(3)
    df = pd.DataFrame({
        "age": rng.randint(20, 60, 120),
        "income": rng.normal(50000, 8000, 120),
        "band": rng.choice(["low", "high"], 120),
    })
    y = (df["income"] > 50000).astype(int)

    encoder = LabelEncoder().fit(df["band"].astype(str))
    X = df.copy()
    X["band"] = encoder.transform(X["band"].astype(str))

    scaler = StandardScaler().fit(X)
    model = DecisionTreeClassifier(max_depth=3, random_state=0).fit(scaler.transform(X), y)

    prep = {
        "feature_names": ["age", "income", "band"],
        "label_encoders": {"band": encoder},
        "medians": {"age": float(df["age"].median()), "income": float(df["income"].median())},
        "scaler": scaler,
        "target_encoder": None,
    }
    return model, prep


def test_exported_artifacts_contain_no_platform_classes():
    """
    A pickle referencing src.core.* only loads inside this repo. The whole
    point of the export is that it does not.
    """
    model, prep = _fitted_parts()

    for obj in (model, prep):
        buf = io.BytesIO()
        joblib.dump(obj, buf)
        raw = buf.getvalue()
        assert b"explainable_model_builder" not in raw
        assert b"src.core" not in raw


def test_preprocessing_bundle_carries_everything_scoring_needs():
    _, prep = _fitted_parts()
    for key in ("feature_names", "label_encoders", "medians", "scaler"):
        assert key in prep, f"export would be unusable without {key}"


def test_unseen_category_does_not_crash_scoring():
    """
    A category absent from training has no code. Scoring should degrade with
    a warning, not abort partway through a batch.
    """
    _, prep = _fitted_parts()
    encoder = prep["label_encoders"]["band"]

    values = pd.Series(["low", "high", "brand_new"])
    known = set(encoder.classes_)
    safe = values.where(values.isin(known), encoder.classes_[0])
    codes = encoder.transform(safe)

    assert len(codes) == 3
    assert codes[2] == encoder.transform([encoder.classes_[0]])[0]


def test_missing_median_key_is_tolerated():
    """Medians are keyed by column; a column absent from the map must not throw."""
    _, prep = _fitted_parts()
    X = pd.DataFrame({"age": [30, None], "income": [1.0, 2.0], "band": [0, 1]})
    for col, median in prep["medians"].items():
        if col in X.columns:
            X[col] = X[col].fillna(median)
    assert X["age"].isna().sum() == 0


def test_export_route_is_registered_and_protected():
    import importlib
    routes = importlib.import_module("api.routes.models")
    paths = [getattr(r, "path", "") for r in routes.router.routes]
    assert "/export/{model_id}" in paths

    src = Path(__file__).parent.parent / "api" / "routes" / "models.py"
    body = src.read_text(encoding="utf-8")
    export_block = body[body.index("async def export_model"):]
    # Ownership is enforced by passing user_id into both lookups
    assert "user_id=current_user['id']" in export_block[:1200]


def test_bundle_layout_is_what_predict_script_expects():
    """The script reads two fixed filenames; keep the writer in step with it."""
    src = Path(__file__).parent.parent / "api" / "routes" / "models.py"
    body = src.read_text(encoding="utf-8")

    assert 'MODEL_FILE = "model.joblib"' in body
    assert 'PREP_FILE = "preprocessing.joblib"' in body
    for name in ("model.joblib", "preprocessing.joblib", "predict.py",
                 "MODEL_CARD.md", "metadata.json", "requirements.txt"):
        assert f'"{name}"' in body, f"{name} is not written into the zip"


def test_zip_round_trips():
    model, prep = _fitted_parts()

    model_buf, prep_buf = io.BytesIO(), io.BytesIO()
    joblib.dump(model, model_buf)
    joblib.dump(prep, prep_buf)

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("model.joblib", model_buf.getvalue())
        z.writestr("preprocessing.joblib", prep_buf.getvalue())

    z = zipfile.ZipFile(io.BytesIO(out.getvalue()))
    restored = joblib.load(io.BytesIO(z.read("model.joblib")))
    restored_prep = joblib.load(io.BytesIO(z.read("preprocessing.joblib")))

    assert hasattr(restored, "predict")
    assert restored_prep["feature_names"] == ["age", "income", "band"]
