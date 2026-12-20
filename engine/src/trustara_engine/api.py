"""
Deterministic core API (M3-02).

    profile(df, config)                     -> dict
    train(df, spec)                         -> TrainedModel
    explain(trained, df, config)            -> dict
    fairness(y_true, y_pred, groups, config) -> dict
    canonical_json(obj)                     -> bytes   (stable bytes for hashing and golden files)

Every function is pure (no I/O, no global state) and seeded: the same inputs
give byte-identical `canonical_json` output.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score, f1_score, log_loss, mean_absolute_error, mean_squared_error, precision_score, r2_score,
    recall_score, roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

Task = Literal["classification", "regression"]
Algorithm = Literal["logistic", "random_forest", "xgboost", "lightgbm", "linear"]


# ── Canonical JSON ─────────────────────────────────────────────────
def _plain(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        if math.isnan(f) or math.isinf(f):
            return None
        return float(f"{f:.12g}")            # stable across BLAS rounding noise
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return [_plain(v) for v in obj.tolist()]
    if obj is pd.NA or obj is pd.NaT:
        return None
    return obj


def canonical_json(obj: Any) -> bytes:
    """Sorted keys, no whitespace, floats at 12 significant digits, NaN -> null."""
    return json.dumps(_plain(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def fingerprint(df: pd.DataFrame) -> str:
    """SHA-256 of the frame's content in a canonical form (column order, dtypes, values)."""
    h = hashlib.sha256()
    h.update(canonical_json([[str(c), str(df[c].dtype)] for c in df.columns]))
    h.update(pd.util.hash_pandas_object(df, index=False).values.tobytes())
    return h.hexdigest()


# ── profile ────────────────────────────────────────────────────────
@dataclass(frozen=True)
class ProfileConfig:
    top_categories: int = 10
    quantiles: tuple[float, ...] = (0.05, 0.25, 0.5, 0.75, 0.95)


def profile(df: pd.DataFrame, config: ProfileConfig | None = None) -> dict[str, Any]:
    """Column types, missingness, distributions, duplicates and a content fingerprint."""
    cfg = config or ProfileConfig()
    columns = []
    for col in df.columns:
        s = df[col]
        entry: dict[str, Any] = {
            "name": str(col), "dtype": str(s.dtype), "missing": int(s.isna().sum()),
            "missing_ratio": float(s.isna().mean()) if len(s) else 0.0, "unique": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            v = s.dropna().astype(float)
            entry["kind"] = "numeric"
            if len(v):
                entry["stats"] = {"mean": v.mean(), "std": v.std(ddof=1) if len(v) > 1 else 0.0,
                                  "min": v.min(), "max": v.max(),
                                  "quantiles": {f"{q:g}": v.quantile(q) for q in cfg.quantiles}}
        else:
            entry["kind"] = "categorical"
            counts = s.astype("string").value_counts(dropna=True)
            counts = counts.sort_values(ascending=False, kind="mergesort")          # stable ties
            top = counts.head(cfg.top_categories)
            entry["top"] = [{"value": str(k), "count": int(c)} for k, c in top.items()]
        columns.append(entry)
    return {
        "rows": int(len(df)), "columns": int(df.shape[1]),
        "duplicate_rows": int(df.duplicated().sum()),
        "fingerprint": fingerprint(df),
        "column_profiles": columns,
    }


# ── train ──────────────────────────────────────────────────────────
@dataclass(frozen=True)
class TrainSpec:
    target: str
    features: tuple[str, ...] | None = None
    task: Task | None = None                     # None = inferred from the target
    algorithm: Algorithm = "random_forest"
    test_size: float = 0.2
    seed: int = 42
    max_categories: int = 50


@dataclass
class TrainedModel:
    pipeline: Pipeline
    task: Task
    target: str
    features: list[str]
    classes: list[Any] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    split: dict[str, int] = field(default_factory=dict)
    algorithm: str = ""

    def summary(self) -> dict[str, Any]:
        return {"task": self.task, "target": self.target, "features": self.features, "classes": self.classes,
                "metrics": self.metrics, "split": self.split, "algorithm": self.algorithm}


def _infer_task(y: pd.Series) -> Task:
    if not pd.api.types.is_numeric_dtype(y) or pd.api.types.is_bool_dtype(y) or y.nunique() <= 10:
        return "classification"
    return "regression"


def _estimator(task: Task, algorithm: Algorithm, seed: int) -> Any:
    if task == "classification":
        if algorithm == "logistic":
            from sklearn.linear_model import LogisticRegression
            return LogisticRegression(max_iter=2000, random_state=seed)
        if algorithm == "xgboost":
            from xgboost import XGBClassifier
            return XGBClassifier(n_estimators=200, max_depth=5, learning_rate=0.1, random_state=seed, n_jobs=1,
                                 eval_metric="logloss", verbosity=0)
        if algorithm == "lightgbm":
            from lightgbm import LGBMClassifier
            return LGBMClassifier(n_estimators=200, random_state=seed, n_jobs=1, deterministic=True,
                                  force_row_wise=True, verbose=-1)
        from sklearn.ensemble import RandomForestClassifier
        return RandomForestClassifier(n_estimators=200, max_depth=12, random_state=seed, n_jobs=1)
    if algorithm in ("linear", "logistic"):
        from sklearn.linear_model import Ridge
        return Ridge(random_state=seed)
    if algorithm == "xgboost":
        from xgboost import XGBRegressor
        return XGBRegressor(n_estimators=200, max_depth=5, learning_rate=0.1, random_state=seed, n_jobs=1, verbosity=0)
    if algorithm == "lightgbm":
        from lightgbm import LGBMRegressor
        return LGBMRegressor(n_estimators=200, random_state=seed, n_jobs=1, deterministic=True, force_row_wise=True,
                             verbose=-1)
    from sklearn.ensemble import RandomForestRegressor
    return RandomForestRegressor(n_estimators=200, max_depth=12, random_state=seed, n_jobs=1)


def train(df: pd.DataFrame, spec: TrainSpec) -> TrainedModel:
    """
    Split first, then fit imputation/encoding/scaling on the training rows only
    (one sklearn Pipeline: no test-set leakage), then evaluate on the held-out rows.
    """
    if spec.target not in df.columns:
        raise ValueError(f"target column {spec.target!r} not in data")
    features = list(spec.features) if spec.features else [c for c in df.columns if c != spec.target]
    missing = [c for c in features if c not in df.columns]
    if missing:
        raise ValueError(f"feature columns not in data: {missing}")
    data = df[features + [spec.target]].dropna(subset=[spec.target])
    X, y = data[features], data[spec.target]
    task = spec.task or _infer_task(y)

    classes: list[Any] = []
    if task == "classification":
        classes = sorted(y.unique().tolist(), key=str)
        y = y.map({c: i for i, c in enumerate(classes)}).astype(int)
        if len(classes) < 2:
            raise ValueError("the target has a single class")

    stratify = y if task == "classification" and y.value_counts().min() >= 2 else None
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=spec.test_size, random_state=spec.seed,
                                              stratify=stratify)

    numeric = [c for c in features if pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c])]
    nominal = [c for c in features if c not in numeric]
    pre = ColumnTransformer(
        [("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
         ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                           ("onehot", OneHotEncoder(handle_unknown="ignore", max_categories=spec.max_categories,
                                                    sparse_output=False))]), nominal)],
        remainder="drop", verbose_feature_names_out=False,
    )
    pipe = Pipeline([("pre", pre), ("model", _estimator(task, spec.algorithm, spec.seed))])
    X_tr_in = X_tr.astype({c: "object" for c in nominal})
    X_te_in = X_te.astype({c: "object" for c in nominal})
    pipe.fit(X_tr_in, y_tr)

    metrics: dict[str, float] = {}
    if task == "classification":
        pred = pipe.predict(X_te_in)
        proba = pipe.predict_proba(X_te_in)
        avg = "binary" if len(classes) == 2 else "macro"
        metrics = {"accuracy": accuracy_score(y_te, pred),
                   "precision": precision_score(y_te, pred, average=avg, zero_division=0),
                   "recall": recall_score(y_te, pred, average=avg, zero_division=0),
                   "f1": f1_score(y_te, pred, average=avg, zero_division=0),
                   "log_loss": log_loss(y_te, proba, labels=list(range(len(classes))))}
        try:
            metrics["roc_auc"] = (roc_auc_score(y_te, proba[:, 1]) if len(classes) == 2
                                  else roc_auc_score(y_te, proba, multi_class="ovr"))
        except ValueError:
            pass
    else:
        pred = pipe.predict(X_te_in)
        metrics = {"rmse": math.sqrt(mean_squared_error(y_te, pred)), "mae": mean_absolute_error(y_te, pred),
                   "r2": r2_score(y_te, pred)}

    return TrainedModel(pipeline=pipe, task=task, target=spec.target, features=features, classes=classes,
                        metrics={k: float(v) for k, v in metrics.items()},
                        split={"train": int(len(X_tr)), "test": int(len(X_te))}, algorithm=spec.algorithm)


# ── explain ────────────────────────────────────────────────────────
@dataclass(frozen=True)
class ExplainConfig:
    sample_size: int = 200
    background_size: int = 100
    top_k: int = 5
    seed: int = 42


def _source_feature(encoded: str, features: list[str]) -> str:
    """Map a one-hot column ('purpose_car') back to its source feature ('purpose')."""
    if encoded in features:
        return encoded
    best = max((f for f in features if encoded.startswith(f + "_")), key=len, default=encoded)
    return best


def explain(trained: TrainedModel, df: pd.DataFrame, config: ExplainConfig | None = None) -> dict[str, Any]:
    """
    SHAP values on a seeded sample, aggregated from encoded columns back to the
    original features. Global importance = mean |SHAP|; per row = top-k signed
    contributions. For classifiers the SHAP values refer to the last class.
    """
    import shap

    cfg = config or ExplainConfig()
    X = df[trained.features]
    nominal = [c for c in trained.features
               if not (pd.api.types.is_numeric_dtype(X[c]) and not pd.api.types.is_bool_dtype(X[c]))]
    X = X.astype({c: "object" for c in nominal})
    sample = X.sample(n=min(cfg.sample_size, len(X)), random_state=cfg.seed).sort_index()
    pre = trained.pipeline.named_steps["pre"]
    model = trained.pipeline.named_steps["model"]
    Z = pre.transform(sample)
    names = list(pre.get_feature_names_out())

    kind = type(model).__name__
    if kind.startswith(("RandomForest", "XGB", "LGBM")):
        explainer = shap.TreeExplainer(model)
        values = explainer.shap_values(Z)
    else:
        background = pre.transform(X.sample(n=min(cfg.background_size, len(X)), random_state=cfg.seed + 1))
        explainer = shap.LinearExplainer(model, background)
        values = explainer.shap_values(Z)
    arr = np.asarray(values)
    if isinstance(values, list):                       # older SHAP: one array per class
        arr = np.asarray(values[-1])
    elif arr.ndim == 3:                                # (rows, features, classes)
        arr = arr[:, :, -1]

    groups: dict[str, list[int]] = {}
    for j, n in enumerate(names):
        groups.setdefault(_source_feature(n, trained.features), []).append(j)
    per_feature = {f: arr[:, idx].sum(axis=1) for f, idx in groups.items()}
    importance = {f: float(np.abs(v).mean()) for f, v in per_feature.items()}
    importance = dict(sorted(importance.items(), key=lambda kv: (-kv[1], kv[0])))

    rows = []
    for i, row_index in enumerate(sample.index):
        contrib = sorted(((f, float(v[i])) for f, v in per_feature.items()), key=lambda kv: (-abs(kv[1]), kv[0]))
        rows.append({"row": int(row_index) if isinstance(row_index, (int, np.integer)) else str(row_index),
                     "top": [{"feature": f, "shap": v} for f, v in contrib[: cfg.top_k]]})
    return {"method": "shap." + type(explainer).__name__, "sample_size": int(len(sample)),
            "global_importance": importance, "rows": rows}


# ── fairness ───────────────────────────────────────────────────────
@dataclass(frozen=True)
class FairnessConfig:
    positive_label: Any = 1
    min_group_size: int = 30


def fairness(y_true: Any, y_pred: Any, groups: Any, config: FairnessConfig | None = None) -> dict[str, Any]:
    """
    Group metrics (selection rate, TPR, FPR, accuracy) and the gaps between
    groups. Groups smaller than `min_group_size` are reported but marked
    `insufficient` and excluded from the gaps — never silently averaged in.
    Confidence intervals and verdicts are added by the policy layer (M4).
    """
    cfg = config or FairnessConfig()
    yt = np.asarray(pd.Series(y_true).to_numpy() == cfg.positive_label)
    yp = np.asarray(pd.Series(y_pred).to_numpy() == cfg.positive_label)
    g = pd.Series(groups).astype("string").fillna("<missing>").to_numpy()
    if not (len(yt) == len(yp) == len(g)):
        raise ValueError("y_true, y_pred and groups must have the same length")

    by_group: dict[str, dict[str, Any]] = {}
    for name in sorted(set(g.tolist())):
        m = g == name
        n = int(m.sum())
        by_group[name] = {
            "n": n,
            "insufficient": n < cfg.min_group_size,
            "selection_rate": float(yp[m].mean()) if n else None,
            "true_positive_rate": float(yp[m & yt].mean()) if (m & yt).any() else None,
            "false_positive_rate": float(yp[m & ~yt].mean()) if (m & ~yt).any() else None,
            "accuracy": float((yp[m] == yt[m]).mean()) if n else None,
        }

    eligible = {k: v for k, v in by_group.items() if not v["insufficient"]}

    def gap(metric: str) -> dict[str, Any] | None:
        vals = {k: v[metric] for k, v in eligible.items() if v[metric] is not None}
        if len(vals) < 2:
            return None
        hi, lo = max(vals.values()), min(vals.values())
        return {"difference": hi - lo, "ratio": (lo / hi) if hi > 0 else None,
                "max_group": max(vals, key=lambda k: (vals[k], k)), "min_group": min(vals, key=lambda k: (vals[k], k))}

    dp, tpr, fpr = gap("selection_rate"), gap("true_positive_rate"), gap("false_positive_rate")
    eo = None
    if tpr and fpr:
        eo = {"difference": max(tpr["difference"], fpr["difference"])}
    return {
        "groups": by_group,
        "eligible_groups": sorted(eligible),
        "insufficient_groups": sorted(k for k, v in by_group.items() if v["insufficient"]),
        "demographic_parity": dp,
        "true_positive_rate_gap": tpr,
        "false_positive_rate_gap": fpr,
        "equalized_odds": eo,
        "min_group_size": cfg.min_group_size,
    }
