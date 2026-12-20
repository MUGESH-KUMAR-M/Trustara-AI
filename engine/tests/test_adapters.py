"""M3-03: every supported model format behind one adapter interface."""

import io

import numpy as np
import pandas as pd
import pytest

from trustara_engine.models.adapters import (
    ExplanationUnavailable, FeatureMismatch, ModelAdapter, UnsupportedFormat, load_model,
)


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"income": rng.normal(50, 10, 400), "debt": rng.normal(20, 5, 400), "age": rng.integers(18, 70, 400)})
    y = ((X["income"] - X["debt"] + rng.normal(0, 3, 400)) > 30).astype(int)
    return X.astype(float), y


def _check(adapter, X, expected_pred, expected_proba=None):
    assert isinstance(adapter, ModelAdapter)
    assert adapter.feature_names == list(X.columns)
    np.testing.assert_array_equal(adapter.predict(X), expected_pred)
    if expected_proba is not None:
        np.testing.assert_allclose(adapter.predict_proba(X), expected_proba, rtol=1e-5, atol=1e-6)
    # extra columns are ignored, missing ones are a clear error
    np.testing.assert_array_equal(adapter.predict(X.assign(extra=1.0)), expected_pred)
    with pytest.raises(FeatureMismatch):
        adapter.predict(X.drop(columns=["debt"]))


def test_sklearn_joblib_requires_explicit_pickle_permission(data):
    import joblib
    from sklearn.linear_model import LogisticRegression

    X, y = data
    model = LogisticRegression().fit(X, y)
    buf = io.BytesIO()
    joblib.dump(model, buf)
    with pytest.raises(PermissionError):
        load_model("sklearn_joblib", buf.getvalue())
    adapter = load_model("sklearn_joblib", buf.getvalue(), allow_pickle=True)
    _check(adapter, X, model.predict(X), model.predict_proba(X))
    assert set(adapter.explain(X.head(20), X.head(20))["global_importance"]) == set(X.columns)


def test_xgboost_json(data, tmp_path):
    from xgboost import XGBClassifier

    X, y = data
    model = XGBClassifier(n_estimators=20, max_depth=3, random_state=0, n_jobs=1).fit(X, y)
    path = tmp_path / "m.json"
    model.get_booster().save_model(path)
    adapter = load_model("xgboost_json", path.read_bytes())
    _check(adapter, X, model.predict(X), model.predict_proba(X))
    imp = adapter.explain(X.head(50))["global_importance"]
    assert max(imp, key=imp.get) in ("income", "debt")


def test_lightgbm_text(data):
    from lightgbm import LGBMClassifier

    X, y = data
    model = LGBMClassifier(n_estimators=30, random_state=0, verbose=-1, n_jobs=1).fit(X, y)
    text = model.booster_.model_to_string().encode()
    adapter = load_model("lightgbm_text", text)
    _check(adapter, X, model.predict(X), model.predict_proba(X))
    assert set(adapter.explain(X.head(30))["global_importance"]) == set(X.columns)


def test_onnx(data):
    pytest.importorskip("onnxruntime")
    skl2onnx = pytest.importorskip("skl2onnx")
    from skl2onnx.common.data_types import FloatTensorType
    from sklearn.ensemble import RandomForestClassifier

    X, y = data
    model = RandomForestClassifier(n_estimators=10, max_depth=4, random_state=0).fit(X.to_numpy(np.float32), y)
    onx = skl2onnx.convert_sklearn(model, initial_types=[("input", FloatTensorType([None, X.shape[1]]))],
                                   options={id(model): {"zipmap": False}})
    adapter = load_model("onnx", onx.SerializeToString(), feature_names=list(X.columns))
    _check(adapter, X, model.predict(X.to_numpy(np.float32)), model.predict_proba(X.to_numpy(np.float32)))


def test_prediction_frame_scores_but_cannot_explain(data):
    X, y = data
    frame = X.assign(prediction=y, score=np.clip(y * 0.8 + 0.1, 0, 1))
    adapter = load_model("prediction_frame", frame, score_column="score")
    assert adapter.feature_names == list(X.columns)
    np.testing.assert_array_equal(adapter.predict(frame), y)
    assert adapter.predict_proba(frame).shape == (len(X), 2)
    with pytest.raises(ExplanationUnavailable):
        adapter.explain(frame)


@pytest.mark.parametrize("fmt", ["xgboost_json", "lightgbm_text", "onnx"])
def test_garbage_is_rejected_as_unsupported(fmt):
    if fmt == "onnx":
        pytest.importorskip("onnxruntime")
    with pytest.raises(UnsupportedFormat):
        load_model(fmt, b"definitely not a model", feature_names=["a"])


def test_unknown_format():
    with pytest.raises(UnsupportedFormat):
        load_model("pmml", b"")
