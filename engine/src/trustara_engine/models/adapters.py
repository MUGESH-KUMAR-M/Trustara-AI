"""
Model adapters (M3-03): one interface over every model format Trustara accepts.

    adapter = load_model(fmt, payload, feature_names=...)
    adapter.predict(X); adapter.predict_proba(X); adapter.feature_names; adapter.explain(X, background)

Formats
* ``sklearn_joblib`` — a pickled scikit-learn estimator/pipeline. **Unpickling
  executes code**: only call it inside the sandboxed heavy worker
  (CLAUDE.md rule 7). The loader refuses unless ``allow_pickle=True``.
* ``xgboost_json`` — ``Booster.save_model("m.json")``; no code execution.
* ``lightgbm_text`` — ``Booster.save_model("m.txt")``; no code execution.
* ``onnx`` — any ONNX graph with one tabular float input (needs ``onnxruntime``).
* ``prediction_frame`` — no model, just a table with the model's outputs; can be
  evaluated (fairness, performance) but not explained.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable

import numpy as np
import pandas as pd

ModelFormat = Literal["sklearn_joblib", "xgboost_json", "lightgbm_text", "onnx", "prediction_frame"]
FORMATS: tuple[str, ...] = ("sklearn_joblib", "xgboost_json", "lightgbm_text", "onnx", "prediction_frame")


class UnsupportedFormat(ValueError):
    """The payload is not a model of the declared format (maps to model.unsupported_format)."""


class FeatureMismatch(ValueError):
    """The data lacks features the model needs (maps to model.feature_mismatch)."""


class ExplanationUnavailable(RuntimeError):
    """This adapter cannot produce explanations (e.g. prediction-only frames)."""


@runtime_checkable
class ModelAdapter(Protocol):
    format: str

    @property
    def feature_names(self) -> list[str]: ...

    def predict(self, X: pd.DataFrame) -> np.ndarray: ...

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None: ...

    def explain(self, X: pd.DataFrame, background: pd.DataFrame | None = None) -> dict[str, Any]: ...


def _select(X: pd.DataFrame, names: list[str]) -> pd.DataFrame:
    missing = [n for n in names if n not in X.columns]
    if missing:
        raise FeatureMismatch(f"missing feature columns: {missing[:10]}")
    return X[names]


def _importance(shap_values: Any, names: list[str]) -> dict[str, Any]:
    arr = np.asarray(shap_values)
    if isinstance(shap_values, list):
        arr = np.asarray(shap_values[-1])
    elif arr.ndim == 3:
        arr = arr[:, :, -1]
    imp = {n: float(np.abs(arr[:, j]).mean()) for j, n in enumerate(names)}
    return {"global_importance": dict(sorted(imp.items(), key=lambda kv: (-kv[1], kv[0]))), "rows": int(arr.shape[0])}


# ── scikit-learn (pickle) ──────────────────────────────────────────
@dataclass
class SklearnAdapter:
    model: Any
    names: list[str]
    format: str = "sklearn_joblib"

    @property
    def feature_names(self) -> list[str]:
        return list(self.names)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.model.predict(_select(X, self.names)))

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None:
        if not hasattr(self.model, "predict_proba"):
            return None
        return np.asarray(self.model.predict_proba(_select(X, self.names)))

    def explain(self, X: pd.DataFrame, background: pd.DataFrame | None = None) -> dict[str, Any]:
        import shap

        Xs = _select(X, self.names)
        fn = self.model.predict_proba if hasattr(self.model, "predict_proba") else self.model.predict
        bg = _select(background, self.names) if background is not None else Xs.head(50)
        explainer = shap.Explainer(fn, bg, seed=0)
        return {"method": "shap.Permutation", **_importance(explainer(Xs).values, self.names)}


# ── XGBoost JSON ───────────────────────────────────────────────────
@dataclass
class XGBoostAdapter:
    booster: Any
    names: list[str]
    format: str = "xgboost_json"

    @property
    def feature_names(self) -> list[str]:
        return list(self.names)

    def _dmatrix(self, X: pd.DataFrame) -> Any:
        import xgboost as xgb
        return xgb.DMatrix(_select(X, self.names).astype(float), feature_names=self.names)

    def _raw(self, X: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.booster.predict(self._dmatrix(X)))

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        out = self._raw(X)
        if self._is_classifier():
            return (out > 0.5).astype(int) if out.ndim == 1 else out.argmax(axis=1)
        return out

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None:
        if not self._is_classifier():
            return None
        out = self._raw(X)
        return np.column_stack([1 - out, out]) if out.ndim == 1 else out

    def _is_classifier(self) -> bool:
        import json
        cfg = json.loads(self.booster.save_config())
        objective = cfg["learner"]["objective"]["name"]
        return objective.startswith(("binary:", "multi:"))

    def explain(self, X: pd.DataFrame, background: pd.DataFrame | None = None) -> dict[str, Any]:
        contrib = self.booster.predict(self._dmatrix(X), pred_contribs=True)
        values = np.asarray(contrib)[..., :-1]            # last column is the bias
        if values.ndim == 3:
            values = values[:, -1, :]
        return {"method": "xgboost.pred_contribs (TreeSHAP)", **_importance(values, self.names)}


# ── LightGBM text ──────────────────────────────────────────────────
@dataclass
class LightGBMAdapter:
    booster: Any
    names: list[str]
    format: str = "lightgbm_text"

    @property
    def feature_names(self) -> list[str]:
        return list(self.names)

    def _is_classifier(self) -> bool:
        objective = str(self.booster.params.get("objective", "") or self.booster.dump_model().get("objective", ""))
        return objective.startswith(("binary", "multiclass", "cross_entropy"))

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None:
        if not self._is_classifier():
            return None
        out = np.asarray(self.booster.predict(_select(X, self.names).astype(float)))
        return np.column_stack([1 - out, out]) if out.ndim == 1 else out

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        out = np.asarray(self.booster.predict(_select(X, self.names).astype(float)))
        if self._is_classifier():
            return (out > 0.5).astype(int) if out.ndim == 1 else out.argmax(axis=1)
        return out

    def explain(self, X: pd.DataFrame, background: pd.DataFrame | None = None) -> dict[str, Any]:
        contrib = np.asarray(self.booster.predict(_select(X, self.names).astype(float), pred_contrib=True))
        k = len(self.names)
        values = contrib[:, :k] if contrib.shape[1] == k + 1 else contrib[:, -(k + 1):-1]
        return {"method": "lightgbm.pred_contrib (TreeSHAP)", **_importance(values, self.names)}


# ── ONNX ───────────────────────────────────────────────────────────
@dataclass
class OnnxAdapter:
    session: Any
    names: list[str]
    format: str = "onnx"

    @property
    def feature_names(self) -> list[str]:
        return list(self.names)

    def _run(self, X: pd.DataFrame) -> list[Any]:
        inp = self.session.get_inputs()[0].name
        return list(self.session.run(None, {inp: _select(X, self.names).to_numpy(dtype=np.float32)}))

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.asarray(self._run(X)[0]).ravel()

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None:
        outs = self._run(X)
        if len(outs) < 2:
            return None
        probs = outs[1]
        if isinstance(probs, list) and probs and isinstance(probs[0], dict):     # ZipMap output
            keys = sorted(probs[0])
            return np.asarray([[row[k] for k in keys] for row in probs], dtype=float)
        return np.asarray(probs, dtype=float)

    def explain(self, X: pd.DataFrame, background: pd.DataFrame | None = None) -> dict[str, Any]:
        import shap

        Xs = _select(X, self.names)
        bg = _select(background, self.names) if background is not None else Xs.head(30)

        def fn(a: np.ndarray) -> np.ndarray:
            frame = pd.DataFrame(a, columns=self.names)
            p = self.predict_proba(frame)
            return p if p is not None else self.predict(frame)

        explainer = shap.Explainer(fn, bg, seed=0)
        return {"method": "shap.Permutation", **_importance(explainer(Xs).values, self.names)}


# ── prediction-only ────────────────────────────────────────────────
@dataclass
class PredictionFrameAdapter:
    frame: pd.DataFrame
    prediction_column: str
    score_column: str | None = None
    format: str = "prediction_frame"

    @property
    def feature_names(self) -> list[str]:
        return [c for c in self.frame.columns if c not in (self.prediction_column, self.score_column)]

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.prediction_column in X.columns:
            return X[self.prediction_column].to_numpy()
        if len(X) != len(self.frame):
            raise FeatureMismatch("prediction frames only score their own rows")
        return self.frame[self.prediction_column].to_numpy()

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None:
        if not self.score_column:
            return None
        src = X if self.score_column in X.columns else self.frame
        s = src[self.score_column].to_numpy(dtype=float)
        return np.column_stack([1 - s, s])

    def explain(self, X: pd.DataFrame, background: pd.DataFrame | None = None) -> dict[str, Any]:
        raise ExplanationUnavailable("a prediction-only upload has no model to explain")


# ── loader ─────────────────────────────────────────────────────────
def load_model(
    fmt: str,
    payload: bytes | pd.DataFrame,
    *,
    feature_names: list[str] | None = None,
    allow_pickle: bool = False,
    prediction_column: str = "prediction",
    score_column: str | None = None,
) -> ModelAdapter:
    """Build the adapter for `fmt`. Raises UnsupportedFormat for bad payloads."""
    if fmt not in FORMATS:
        raise UnsupportedFormat(f"unknown model format {fmt!r}; expected one of {FORMATS}")

    if fmt == "prediction_frame":
        if not isinstance(payload, pd.DataFrame) or prediction_column not in payload.columns:
            raise UnsupportedFormat(f"a prediction frame needs a {prediction_column!r} column")
        return PredictionFrameAdapter(payload, prediction_column, score_column)

    if not isinstance(payload, (bytes, bytearray)):
        raise UnsupportedFormat("expected the model file's bytes")
    data = bytes(payload)

    if fmt == "sklearn_joblib":
        if not allow_pickle:
            raise PermissionError("pickled models execute code; load them only in the sandboxed worker "
                                  "(allow_pickle=True)")
        import joblib
        try:
            model = joblib.load(io.BytesIO(data))
        except Exception as exc:
            raise UnsupportedFormat("not a joblib/pickle file") from exc
        if not hasattr(model, "predict"):
            raise UnsupportedFormat("the pickle does not contain a model with predict()")
        names = feature_names or [str(n) for n in getattr(model, "feature_names_in_", [])]
        if not names:
            raise UnsupportedFormat("feature names are required for models fitted without column names")
        return SklearnAdapter(model, names)

    if fmt == "xgboost_json":
        import xgboost as xgb
        booster = xgb.Booster()
        try:
            booster.load_model(bytearray(data))
        except Exception as exc:
            raise UnsupportedFormat("not an XGBoost JSON/UBJ model") from exc
        names = feature_names or list(booster.feature_names or [])
        if not names:
            raise UnsupportedFormat("the XGBoost model has no feature names; pass feature_names")
        return XGBoostAdapter(booster, names)

    if fmt == "lightgbm_text":
        import lightgbm as lgb
        try:
            booster = lgb.Booster(model_str=data.decode("utf-8"))
        except Exception as exc:
            raise UnsupportedFormat("not a LightGBM text model") from exc
        names = feature_names or list(booster.feature_name())
        return LightGBMAdapter(booster, names)

    # onnx
    try:
        import onnxruntime as ort
    except ImportError as exc:                                         # pragma: no cover
        raise UnsupportedFormat("ONNX support needs `pip install trustara-engine[onnx]`") from exc
    try:
        session = ort.InferenceSession(data, providers=["CPUExecutionProvider"])
    except Exception as exc:
        raise UnsupportedFormat("not a valid ONNX model") from exc
    if not feature_names:
        raise UnsupportedFormat("ONNX models need feature_names (graph inputs are a single tensor)")
    return OnnxAdapter(session, list(feature_names))
