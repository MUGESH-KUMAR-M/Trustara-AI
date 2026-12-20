"""M3-02: the core API is pure, seeded and byte-for-byte reproducible."""

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import trustara_engine as te
from trustara_engine.data.benchmarks import load_dataset

GOLDEN = Path(__file__).parent / "golden"


@pytest.fixture(scope="module")
def german():
    df, target, sensitive = load_dataset("german")
    return df, target, sensitive


@pytest.fixture(scope="module")
def german_raw():
    """German Credit with its original string categories (the loader label-encodes them)."""
    from trustara_engine.data.benchmarks import default_data_dir
    return pd.read_csv(Path(default_data_dir()) / "german_credit.csv"), "class"


@pytest.fixture(scope="module")
def adult():
    df, target, sensitive = load_dataset("adult")
    return df.head(3000).reset_index(drop=True), target, sensitive


def test_profile_matches_golden_file(german):
    df, _, _ = german
    out = te.canonical_json(te.profile(df))
    golden = GOLDEN / "german_profile.json"
    if os.getenv("UPDATE_GOLDEN") == "1":
        golden.parent.mkdir(exist_ok=True)
        golden.write_bytes(out)
    assert golden.exists(), "golden file missing; create it with UPDATE_GOLDEN=1"
    assert out == golden.read_bytes(), "profile output changed; rerun with UPDATE_GOLDEN=1 if intended"


@pytest.mark.parametrize("dataset", ["german", "adult"])
def test_train_explain_fairness_are_byte_identical_across_runs(dataset, request):
    df, target, sensitive = request.getfixturevalue(dataset)
    spec = te.TrainSpec(target=target, algorithm="random_forest", seed=7)

    def run() -> bytes:
        trained = te.train(df, spec)
        expl = te.explain(trained, df, te.ExplainConfig(sample_size=60, seed=7))
        X = df[trained.features].astype({c: "object" for c in trained.features
                                         if not pd.api.types.is_numeric_dtype(df[c])})
        y_pred = trained.pipeline.predict(X)
        y_true = df[target].map({c: i for i, c in enumerate(trained.classes)})
        fair = te.fairness(y_true, y_pred, df[sensitive])
        return te.canonical_json({"model": trained.summary(), "explain": expl, "fairness": fair})

    assert run() == run()


def test_preprocessing_is_fitted_on_training_rows_only(german_raw):
    df, target = german_raw
    trained = te.train(df, te.TrainSpec(target=target, seed=3, test_size=0.25))
    pre = trained.pipeline.named_steps["pre"]
    scaler = pre.named_transformers_["num"].named_steps["scale"]
    assert scaler.n_samples_seen_ == trained.split["train"] == 750
    from sklearn.model_selection import train_test_split
    y = df[target].map({c: i for i, c in enumerate(trained.classes)})
    X_tr, _, _, _ = train_test_split(df[trained.features], y, test_size=0.25, random_state=3, stratify=y)
    first_numeric = pre.transformers_[0][2][0]
    assert np.isclose(scaler.mean_[0], X_tr[first_numeric].mean())
    assert not np.isclose(scaler.mean_[0], df[first_numeric].mean(), rtol=0, atol=1e-12)


def test_unknown_categories_at_predict_time_do_not_crash(german_raw):
    df, target = german_raw
    trained = te.train(df, te.TrainSpec(target=target, algorithm="logistic", seed=1))
    row = df[trained.features].head(1).copy()
    row["purpose"] = "time-travel"
    assert trained.pipeline.predict(row.astype({c: "object" for c in row.columns if row[c].dtype == object})).shape == (1,)


def test_explanations_are_on_original_features(german_raw):
    df, target = german_raw
    trained = te.train(df, te.TrainSpec(target=target, algorithm="logistic", seed=1))
    out = te.explain(trained, df, te.ExplainConfig(sample_size=40))
    assert set(out["global_importance"]) <= set(trained.features)
    assert out["rows"][0]["top"] and len(out["rows"]) == 40


def test_fairness_matches_fairlearn_reference_values():
    from fairlearn.metrics import demographic_parity_difference, equalized_odds_difference

    rng = np.random.default_rng(0)
    groups = rng.choice(["a", "b", "c"], size=2000, p=[0.5, 0.3, 0.2])
    y_true = rng.integers(0, 2, size=2000)
    y_pred = (rng.random(2000) < np.where(groups == "a", 0.6, 0.4)).astype(int)
    out = te.fairness(y_true, y_pred, groups)
    assert abs(out["demographic_parity"]["difference"]
               - demographic_parity_difference(y_true, y_pred, sensitive_features=groups)) < 1e-9
    assert abs(out["equalized_odds"]["difference"]
               - equalized_odds_difference(y_true, y_pred, sensitive_features=groups)) < 1e-9


def test_small_groups_are_insufficient_not_averaged_in():
    groups = ["big"] * 200 + ["tiny"] * 10
    y_true = [1, 0] * 105
    y_pred = [1] * 200 + [0] * 10
    out = te.fairness(y_true, y_pred, groups, te.FairnessConfig(min_group_size=30))
    assert out["insufficient_groups"] == ["tiny"]
    assert out["demographic_parity"] is None            # one eligible group: no gap, not a fake 0
    assert out["groups"]["tiny"]["n"] == 10


def test_canonical_json_is_stable_and_strict():
    assert te.canonical_json({"b": 1, "a": np.float64(0.1 + 0.2)}) == b'{"a":0.3,"b":1}'
    assert te.canonical_json({"x": float("nan")}) == b'{"x":null}'
