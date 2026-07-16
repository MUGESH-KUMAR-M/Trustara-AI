"""
Multi-seed evaluation of Fairlearn ExponentiatedGradient on Adult & COMPAS.
ExponentiatedGradient is inherently non-deterministic (randomized classifier mixture),
so we MUST report mean std across 5 seeds. Single-run point estimates are meaningless.

Usage:
    python scripts/run_fairlearn_multi_seed.py
Output:
    results/fairlearn_multi_seed.csv  per-seed results
    results/fairlearn_multi_seed_summary.json  mean +/- std summary
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd

SEEDS = [42, 123, 456, 789, 999]

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from src.utils.benchmark_datasets import load_dataset
from sklearn.linear_model import LogisticRegression


def evaluate_active_mitigation(dataset_name: str, seed: int) -> Dict:
    np.random.seed(seed)
    df, target, sensitive = load_dataset(dataset_name)
    X = df.drop(columns=[target])
    y = df[target]

    from sklearn.model_selection import train_test_split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=seed,
        stratify=y if y.nunique() < 20 else None,
    )

    from sklearn.preprocessing import StandardScaler
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train.select_dtypes(include=[np.number]))
    X_test_s = scaler.transform(X_test.select_dtypes(include=[np.number]))

    base_clf = LogisticRegression(max_iter=1000, random_state=seed)
    base_clf.fit(X_train_s, y_train)

    # Groups
    sens_train = X_train[sensitive].values
    sens_test = X_test[sensitive].values
    groups = np.unique(sens_test)

    preds_base = base_clf.predict(X_test_s)
    pr_base = {g: preds_base[sens_test == g].mean() for g in groups}
    di_before = min(pr_base.values()) / max(pr_base.values()) if max(pr_base.values()) > 0 else 0.0

    # Active mitigation via Fairlearn ExponentiatedGradient
    # Use a clone so the base estimator is fresh for ExponentiatedGradient
    from sklearn.base import clone
    try:
        from fairlearn.reductions import ExponentiatedGradient, DemographicParity
        active_clf = ExponentiatedGradient(
            estimator=clone(base_clf),
            constraints=DemographicParity(),
            eps=0.01,
            max_iter=50,
        )
        active_clf.fit(X_train_s, y_train, sensitive_features=sens_train)
        preds_active = active_clf.predict(X_test_s)
        pr_active = {g: preds_active[sens_test == g].mean() for g in groups}
        di_active = min(pr_active.values()) / max(pr_active.values()) if max(pr_active.values()) > 0 else 0.0
    except Exception as e:
        print(f"  Active mitigation failed: {e}")
        di_active = None

    return {
        "dataset": dataset_name,
        "seed": seed,
        "di_before": round(di_before, 4),
        "di_active": round(di_active, 4) if di_active is not None else None,
        "n_train": len(X_train),
        "n_test": len(X_test),
    }


def main():
    datasets = ["adult", "compas"]
    all_results: List[Dict] = []

    for ds in datasets:
        print(f"\n{'=' * 50}")
        print(f"Dataset: {ds}")
        print(f"{'=' * 50}")
        for seed in SEEDS:
            print(f"  Seed {seed} ...", end=" ", flush=True)
            try:
                res = evaluate_active_mitigation(ds, seed)
                all_results.append(res)
                print(f"DI_before={res['di_before']:.4f} DI_active={res['di_active']}")
            except Exception as e:
                print(f"ERROR: {e}")
                import traceback
                traceback.print_exc()

    df = pd.DataFrame(all_results)

    csv_path = ROOT / "results" / "fairlearn_multi_seed.csv"
    df.to_csv(csv_path, index=False)
    print(f"\nPer-seed results saved to {csv_path}")

    summary = {}
    for ds in datasets:
        subset = df[df["dataset"] == ds]
        di_active_vals = subset["di_active"].dropna()
        summary[ds] = {
            "n_seeds": len(subset),
            "di_before_mean": round(float(subset["di_before"].mean()), 4),
            "di_before_std": round(float(subset["di_before"].std()), 4),
            "di_active_mean": round(float(di_active_vals.mean()), 4),
            "di_active_std": round(float(di_active_vals.std()), 4),
            "di_active_values": [round(float(v), 4) for v in di_active_vals.values],
        }

    summary_path = ROOT / "results" / "fairlearn_multi_seed_summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary saved to {summary_path}")

    print(f"\n{'=' * 50}")
    print("MULTI-SEED FAIRLEARN SUMMARY")
    print(f"{'=' * 50}")
    for ds in datasets:
        s = summary[ds]
        print(f"\n{ds.upper()}:")
        print(f"  DI before:   {s['di_before_mean']:.4f} +/- {s['di_before_std']:.4f}")
        print(f"  DI active:   {s['di_active_mean']:.4f} +/- {s['di_active_std']:.4f}")
        print(f"  Active vals: {s['di_active_values']}")
        if s['di_active_mean'] != 0:
            print(f"  Std/Mean:    {s['di_active_std'] / abs(s['di_active_mean']):.2%}")


if __name__ == "__main__":
    main()
