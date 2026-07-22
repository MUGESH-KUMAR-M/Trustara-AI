"""
Synthetic drift-injection benchmark for training-time explanation drift detection.

Generates 15 tabular classification datasets (10 with known injected concept shift,
5 negative controls). Each dataset includes ground_truth.json recording the exact
injection point and affected features.

Usage:
    python scripts/large_synthetic_drift_benchmark.py --generate
    python scripts/large_synthetic_drift_benchmark.py --sanity-check
    python scripts/large_synthetic_drift_benchmark.py --generate --sanity-check
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.preprocessing import StandardScaler

SEED = 42
N_SAMPLES = 20000
N_FEATURES = 15
CHUNK_SIZE = 4000
N_EPOCHS = 5
NOISE_SCALE = 0.35

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "data" / "large_synthetic_drift"


@dataclass
class DriftSpec:
    benchmark_id: str
    has_drift: bool
    injection_epoch: Optional[int]  # 1-indexed; None for negative controls
    injection_type: Optional[str]
    affected_features: List[str]
    secondary_feature: Optional[str] = None


# 10 drift variants + 5 negative controls
DRIFT_SPECS: List[DriftSpec] = [
    DriftSpec("drift_001", True, 2, "flip_sign", ["feature_2", "feature_10", "feature_5", "feature_12"]),
    DriftSpec("drift_002", True, 2, "scale_double_halve", ["feature_1", "feature_8", "feature_3", "feature_14"]),
    DriftSpec("drift_003", True, 2, "swap_importance", ["feature_4", "feature_11", "feature_0", "feature_6"]),
    DriftSpec("drift_004", True, 3, "flip_sign", ["feature_0", "feature_6", "feature_1", "feature_9"]),
    DriftSpec("drift_005", True, 3, "flip_sign", ["feature_6", "feature_3", "feature_13", "feature_7"]),
    DriftSpec("drift_006", True, 3, "scale_double_halve", ["feature_3", "feature_12", "feature_5", "feature_10"]),
    DriftSpec("drift_007", True, 3, "swap_importance", ["feature_5", "feature_9", "feature_1", "feature_8"]),
    DriftSpec("drift_008", True, 4, "flip_sign", ["feature_7", "feature_14", "feature_2", "feature_11"]),
    DriftSpec("drift_009", True, 4, "scale_double_halve", ["feature_10", "feature_14", "feature_0", "feature_4"]),
    DriftSpec("drift_010", True, 4, "swap_importance", ["feature_2", "feature_13", "feature_6", "feature_12"]),
    DriftSpec("control_001", False, None, None, []),
    DriftSpec("control_002", False, None, None, []),
    DriftSpec("control_003", False, None, None, []),
    DriftSpec("control_004", False, None, None, []),
    DriftSpec("control_005", False, None, None, []),
]


def _feature_names() -> List[str]:
    return [f"feature_{i}" for i in range(N_FEATURES)]


def _base_weights(rng: np.random.Generator) -> np.ndarray:
    w = rng.normal(0, 1.0, size=N_FEATURES)
    # Ensure a few strong signal features for detectable drift
    w[0] = 2.5
    w[3] = -2.0
    w[6] = 1.8
    w[10] = -1.6
    return w


def _apply_injection(
    weights: np.ndarray,
    injection_type: str,
    spec: DriftSpec,
) -> np.ndarray:
    w = weights.copy()
    
    # We apply the injection logic to pairs of features (or singly for flip_sign)
    if injection_type == "flip_sign":
        for feat in spec.affected_features:
            idx = int(feat.split("_")[1])
            w[idx] *= -3.0
    elif injection_type == "scale_double_halve":
        for i in range(0, len(spec.affected_features) - 1, 2):
            idx1 = int(spec.affected_features[i].split("_")[1])
            idx2 = int(spec.affected_features[i+1].split("_")[1])
            w[idx1] *= 5.0
            w[idx2] *= 0.2
    elif injection_type == "swap_importance":
        for i in range(0, len(spec.affected_features) - 1, 2):
            idx1 = int(spec.affected_features[i].split("_")[1])
            idx2 = int(spec.affected_features[i+1].split("_")[1])
            w[idx1], w[idx2] = w[idx2], w[idx1]
    else:
        raise ValueError(f"Unknown injection_type: {injection_type}")
    return w


def _chunk_for_index(sample_index: int) -> int:
    """Return 1-indexed epoch/chunk for a sample index."""
    return sample_index // CHUNK_SIZE + 1


def generate_benchmark(spec: DriftSpec, rng: np.random.Generator) -> Tuple[pd.DataFrame, Dict]:
    feature_names = _feature_names()
    base_w = _base_weights(rng)

    X = rng.normal(0, 1.0, size=(N_SAMPLES, N_FEATURES))
    X[:, 0] = (X[:, 0] > 0).astype(float)
    y = np.zeros(N_SAMPLES, dtype=int)
    per_sample_weights: List[np.ndarray] = []
    chunk_weight_snapshots: Dict[int, np.ndarray] = {}

    for i in range(N_SAMPLES):
        chunk = _chunk_for_index(i)
        w = base_w.copy()

        if spec.has_drift and spec.injection_epoch is not None and chunk >= spec.injection_epoch:
            w = _apply_injection(base_w, spec.injection_type, spec)

        if chunk not in chunk_weight_snapshots:
            chunk_weight_snapshots[chunk] = w.copy()

        per_sample_weights.append(w)
        logit = float(np.dot(X[i], w) + rng.normal(0, NOISE_SCALE))
        y[i] = int(logit > 0)

    df = pd.DataFrame(X, columns=feature_names)
    df["target"] = y

    chunks = []
    for epoch in range(1, N_EPOCHS + 1):
        start = (epoch - 1) * CHUNK_SIZE
        end = epoch * CHUNK_SIZE
        chunks.append(
            {
                "epoch": epoch,
                "start_index": start,
                "end_index": end,
                "cumulative_samples": end,
                "cumulative_fraction": round(end / N_SAMPLES, 2),
            }
        )

    injection_sample_index = (
        (spec.injection_epoch - 1) * CHUNK_SIZE if spec.injection_epoch else None
    )

    weight_delta = {}
    if spec.has_drift and spec.injection_epoch:
        before = chunk_weight_snapshots[spec.injection_epoch - 1]
        after = chunk_weight_snapshots[spec.injection_epoch]
        for fname in feature_names:
            idx = int(fname.split("_")[1])
            delta = float(after[idx] - before[idx])
            if abs(delta) > 1e-9:
                weight_delta[fname] = {
                    "before": float(before[idx]),
                    "after": float(after[idx]),
                    "delta": delta,
                }

    ground_truth = {
        "benchmark_id": spec.benchmark_id,
        "has_drift": spec.has_drift,
        "injection_epoch": spec.injection_epoch,
        "injection_fraction": (
            round(spec.injection_epoch / N_EPOCHS, 2) if spec.injection_epoch else None
        ),
        "injection_sample_index": injection_sample_index,
        "injection_type": spec.injection_type,
        "affected_features": spec.affected_features,
        "secondary_feature": spec.secondary_feature,
        "weight_changes_at_injection": weight_delta,
        "n_samples": N_SAMPLES,
        "n_features": N_FEATURES,
        "chunk_size": CHUNK_SIZE,
        "n_epochs": N_EPOCHS,
        "noise_scale": NOISE_SCALE,
        "base_weights": {f"feature_{i}": float(base_w[i]) for i in range(N_FEATURES)},
        "chunks": chunks,
        "generation_seed": SEED,
        "variant_seed": int(rng.integers(0, 2**31 - 1)),
    }

    return df, ground_truth


def save_benchmark(spec: DriftSpec, df: pd.DataFrame, ground_truth: Dict) -> Path:
    out_dir = OUTPUT_DIR / spec.benchmark_id
    out_dir.mkdir(parents=True, exist_ok=True)

    df.to_csv(out_dir / "data.csv", index=False)
    df.to_parquet(out_dir / "data.parquet", index=False)

    with open(out_dir / "ground_truth.json", "w", encoding="utf-8") as f:
        json.dump(ground_truth, f, indent=2)

    return out_dir


def generate_all() -> List[Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    paths = []

    for i, spec in enumerate(DRIFT_SPECS):
        # Controls share base seed; drift variants get distinct sub-seeds
        variant_seed = SEED if not spec.has_drift else SEED + i + 1
        rng = np.random.default_rng(variant_seed)
        df, ground_truth = generate_benchmark(spec, rng)
        out_dir = save_benchmark(spec, df, ground_truth)
        paths.append(out_dir)
        manifest.append(
            {
                "benchmark_id": spec.benchmark_id,
                "path": str(out_dir.relative_to(ROOT)),
                "has_drift": spec.has_drift,
                "injection_epoch": spec.injection_epoch,
                "injection_type": spec.injection_type,
                "affected_features": spec.affected_features,
            }
        )

    with open(OUTPUT_DIR / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "n_benchmarks": len(DRIFT_SPECS),
                "n_drift": sum(1 for s in DRIFT_SPECS if s.has_drift),
                "n_controls": sum(1 for s in DRIFT_SPECS if not s.has_drift),
                "benchmarks": manifest,
            },
            f,
            indent=2,
        )

    return paths


def _cumulative_accuracy_curve(df: pd.DataFrame) -> List[Dict]:
    """Train logistic regression on cumulative chunks; return per-epoch metrics."""
    feature_cols = _feature_names()
    X_all = df[feature_cols].values
    y_all = df["target"].values
    curve = []

    for epoch in range(1, N_EPOCHS + 1):
        n = epoch * CHUNK_SIZE
        X = X_all[:n]
        y = y_all[:n]
        split = int(n * 0.8)
        X_train, X_test = X[:split], X[split:n]
        y_train, y_test = y[:split], y[split:n]

        scaler = StandardScaler()
        X_train_s = scaler.fit_transform(X_train)
        X_test_s = scaler.transform(X_test)

        clf = LogisticRegression(max_iter=1000, random_state=SEED)
        clf.fit(X_train_s, y_train)
        acc = accuracy_score(y_test, clf.predict(X_test_s))
        curve.append(
            {
                "epoch": epoch,
                "cumulative_samples": n,
                "holdout_accuracy": round(float(acc), 4),
                "coefficients": {
                    feature_cols[i]: round(float(clf.coef_[0][i]), 4)
                    for i in range(N_FEATURES)
                },
            }
        )
    return curve


def sanity_check_benchmark(spec: DriftSpec, df: pd.DataFrame, ground_truth: Dict) -> Dict:
    curve = _cumulative_accuracy_curve(df)
    accs = [c["holdout_accuracy"] for c in curve]

    result = {
        "benchmark_id": spec.benchmark_id,
        "has_drift": spec.has_drift,
        "accuracy_by_epoch": curve,
        "max_accuracy_drop": None,
        "drop_at_injection_epoch": None,
        "coefficient_shift_detected": False,
        "sanity_pass": False,
        "notes": [],
    }

    if spec.has_drift and spec.injection_epoch:
        inj = spec.injection_epoch
        if inj > 1:
            drop = accs[inj - 2] - accs[inj - 1]
            result["drop_at_injection_epoch"] = round(float(drop), 4)
        # Largest drop across any epoch transition
        drops = [accs[i - 1] - accs[i] for i in range(1, len(accs))]
        result["max_accuracy_drop"] = round(float(max(drops)), 4)

        primary = spec.affected_features[0]
        coef_before = curve[inj - 2]["coefficients"][primary] if inj > 1 else None
        coef_after = curve[inj - 1]["coefficients"][primary]
        if coef_before is not None:
            sign_flip = np.sign(coef_before) != np.sign(coef_after) and abs(coef_after) > 0.05
            magnitude_change = abs(coef_after - coef_before) > 0.15
            result["coefficient_shift_detected"] = bool(sign_flip or magnitude_change)
            result["coefficient_change"] = {
                "feature": primary,
                "before": coef_before,
                "after": coef_after,
            }

        # Pass if accuracy drops OR coefficient shifts at/near injection
        acc_signal = (result["drop_at_injection_epoch"] or 0) > 0.02 or (
            result["max_accuracy_drop"] > 0.03
        )
        coef_signal = result["coefficient_shift_detected"]
        result["sanity_pass"] = bool(acc_signal or coef_signal)
        if not result["sanity_pass"]:
            result["notes"].append(
                "Weak injection signal: consider stronger weight perturbation or lower noise."
            )
    else:
        # Negative control: accuracy should stay relatively stable
        acc_range = max(accs) - min(accs)
        result["accuracy_range"] = round(float(acc_range), 4)
        result["sanity_pass"] = acc_range < 0.08
        if not result["sanity_pass"]:
            result["notes"].append("Control dataset shows large accuracy swing without injected drift.")

    return result


def run_sanity_checks() -> Dict:
    results = []
    for spec in DRIFT_SPECS[:5]:
        bench_dir = OUTPUT_DIR / spec.benchmark_id
        if not (bench_dir / "data.csv").exists():
            raise FileNotFoundError(
                f"Missing {bench_dir / 'data.csv'}. Run with --generate first."
            )
        df = pd.read_csv(bench_dir / "data.csv")
        with open(bench_dir / "ground_truth.json", encoding="utf-8") as f:
            ground_truth = json.load(f)
        results.append(sanity_check_benchmark(spec, df, ground_truth))

    summary = {
        "n_total": len(results),
        "n_pass": sum(1 for r in results if r["sanity_pass"]),
        "n_fail": sum(1 for r in results if not r["sanity_pass"]),
        "drift_pass": sum(1 for r in results if r["has_drift"] and r["sanity_pass"]),
        "drift_total": sum(1 for r in results if r["has_drift"]),
        "control_pass": sum(
            1 for r in results if (not r["has_drift"]) and r["sanity_pass"]
        ),
        "control_total": sum(1 for r in results if not r["has_drift"]),
        "results": results,
    }

    with open(OUTPUT_DIR / "sanity_check_report.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


def print_sanity_summary(summary: Dict) -> None:
    print("\n" + "=" * 60)
    print("SYNTHETIC DRIFT BENCHMARK — SANITY CHECK")
    print("=" * 60)
    print(f"Total: {summary['n_pass']}/{summary['n_total']} passed")
    print(f"Drift variants: {summary['drift_pass']}/{summary['drift_total']} passed")
    print(f"Negative controls: {summary['control_pass']}/{summary['control_total']} passed")
    print("-" * 60)
    for r in summary["results"]:
        status = "PASS" if r["sanity_pass"] else "FAIL"
        if r["has_drift"]:
            print(
                f"{r['benchmark_id']:12} {status}  "
                f"inj_epoch={ground_truth_epoch(r)}  "
                f"acc_drop@inj={r.get('drop_at_injection_epoch')}  "
                f"coef_shift={r.get('coefficient_shift_detected')}"
            )
        else:
            print(
                f"{r['benchmark_id']:12} {status}  "
                f"acc_range={r.get('accuracy_range')}"
            )
        for note in r.get("notes", []):
            print(f"             note: {note}")


def ground_truth_epoch(r: Dict) -> str:
    spec = next(s for s in DRIFT_SPECS if s.benchmark_id == r["benchmark_id"])
    return str(spec.injection_epoch)


def main():
    parser = argparse.ArgumentParser(description="Synthetic drift-injection benchmark")
    parser.add_argument(
        "--generate", action="store_true", help="Generate 15 benchmark datasets"
    )
    parser.add_argument(
        "--sanity-check",
        action="store_true",
        help="Run sanity checks on generated benchmarks",
    )
    args = parser.parse_args()

    if not args.generate and not args.sanity_check:
        parser.print_help()
        sys.exit(0)

    if args.generate:
        paths = generate_all()
        print(f"Generated {len(paths)} benchmarks under {OUTPUT_DIR}")
        for p in paths:
            print(f"  {p.relative_to(ROOT)}")

    if args.sanity_check:
        summary = run_sanity_checks()
        print_sanity_summary(summary)
        if summary["n_fail"] > 0:
            sys.exit(1)


if __name__ == "__main__":
    main()
