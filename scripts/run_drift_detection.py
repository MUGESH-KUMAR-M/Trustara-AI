"""
Run 3 architectures × 15 benchmarks × 5 seeds = 225 drift-detection experiments.

Each run:
  - Loads a synthetic drift benchmark (data.csv + ground_truth.json)
  - Trains a PyTorch model for 20 epochs with TrustaraPyTorchCallback
  - Computes epoch-by-epoch SHAP ranking via GradientExplainer
  - Tracks Kendall-tau trajectory and detects critical moments
  - Also computes PSI per-epoch as a baseline

Output: results/drift_detection_raw.json — full per-run results for evaluation.
"""

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.preprocessing import StandardScaler
from scipy.stats import kendalltau

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.core.temporal_explainer import TemporalExplainer
from src.core.callbacks import TrustaraPyTorchCallback
from src.core.drift_baselines import calculate_psi
from pytorch_architectures import ARCHITECTURES

SEEDS = [42, 123, 456, 789, 999]
N_EPOCHS = 20
BATCH_SIZE = 256
LR = 0.001
VAL_SIZE = 200  # fixed validation subset for SHAP

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_DIR = ROOT / "data" / "synthetic_drift"
OUTPUT_DIR = ROOT / "results"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
logger = logging.getLogger(__name__)


def load_benchmark(benchmark_id: str) -> Tuple[pd.DataFrame, Dict]:
    bench_dir = BENCHMARK_DIR / benchmark_id
    df = pd.read_csv(bench_dir / "data.csv")
    with open(bench_dir / "ground_truth.json", encoding="utf-8") as f:
        ground_truth = json.load(f)
    return df, ground_truth


def compute_tau_trajectory(shap_history: List[Dict]) -> Tuple[List[float], List[int]]:
    """Compute Kendall-tau between consecutive epochs from shap_history."""
    taus: List[float] = []
    flagged_epochs: List[int] = []
    for i in range(1, len(shap_history)):
        prev = shap_history[i - 1]["feature_importance"]
        curr = shap_history[i]["feature_importance"]
        all_features = list(set(prev.keys()) | set(curr.keys()))
        prev_vals = [prev.get(f, 0.0) for f in all_features]
        curr_vals = [curr.get(f, 0.0) for f in all_features]
        tau, _ = kendalltau(prev_vals, curr_vals)
        if np.isnan(tau):
            tau = 1.0
        taus.append(tau)
    return taus, flagged_epochs


def compute_psi_trajectory(shap_history: List[Dict]) -> List[float]:
    """Compute PSI between consecutive epochs from shap_history."""
    psi_scores: List[float] = []
    for i in range(1, len(shap_history)):
        prev_imp = shap_history[i - 1]["feature_importance"]
        curr_imp = shap_history[i]["feature_importance"]
        all_features = list(set(prev_imp.keys()) | set(curr_imp.keys()))
        prev_arr = np.array([prev_imp.get(f, 0.0) for f in all_features])
        curr_arr = np.array([curr_imp.get(f, 0.0) for f in all_features])
        psi = calculate_psi(prev_arr, curr_arr, buckets=10)
        psi_scores.append(psi)
    return psi_scores


def run_single_experiment(
    benchmark_id: str,
    ground_truth: Dict,
    arch_name: str,
    arch_class,
    seed: int,
) -> Dict:
    """Run one experiment: train model, track SHAP, return results."""
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)

    df, _ = load_benchmark(benchmark_id)
    feature_cols = [c for c in df.columns if c != "target"]
    X = df[feature_cols].values.astype(np.float32)
    y = df["target"].values.astype(np.float32)

    scaler = StandardScaler()
    X = scaler.fit_transform(X)

    split = int(len(X) * 0.8)
    X_train, X_test = X[:split], X[split:]
    y_train, y_test = y[:split], y[split:]

    X_val = X_test[:VAL_SIZE]
    y_val = y_test[:VAL_SIZE]

    if len(X_train) == 0:
        X_train, y_train = X_test, y_test

    model = arch_class(input_dim=X.shape[1]).to(DEVICE)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = optim.Adam(model.parameters(), lr=LR)

    explainer = TemporalExplainer()
    callback = TrustaraPyTorchCallback(
        explainer=explainer,
        X_val=X_val,
        val_batch_size=VAL_SIZE,
        device=DEVICE,
    )

    # Training loop
    model.train()
    dataset_size = len(X_train)
    for epoch in range(N_EPOCHS):
        permutation = np.random.permutation(dataset_size)
        X_shuffled = X_train[permutation]
        y_shuffled = y_train[permutation]

        for start in range(0, dataset_size, BATCH_SIZE):
            end = min(start + BATCH_SIZE, dataset_size)
            X_batch = torch.FloatTensor(X_shuffled[start:end]).to(DEVICE)
            y_batch = torch.FloatTensor(y_shuffled[start:end]).to(DEVICE).unsqueeze(1)

            optimizer.zero_grad()
            outputs = model(X_batch)
            loss = criterion(outputs, y_batch)
            loss.backward()
            optimizer.step()

        callback.on_epoch_end(model, epoch)

    # Compute Kendall-tau trajectory from saved SHAP history
    tau_trajectory, _ = compute_tau_trajectory(explainer.shap_history)
    psi_trajectory = compute_psi_trajectory(explainer.shap_history)

    # Get critical moments from TemporalExplainer
    critical_moments = explainer.critical_moments
    detected_epochs_tau = [m["epoch"] for m in critical_moments]

    # PSI-based detection (threshold = 0.05, standard for PSI)
    psi_threshold = 0.05
    detected_epochs_psi = []
    for i, psi in enumerate(psi_trajectory):
        if psi > psi_threshold:
            detected_epochs_psi.append(i + 2)  # epoch 2-indexed

    # Per-epoch tau values for threshold sweep
    per_epoch_tau = {}
    for i, tau_val in enumerate(tau_trajectory):
        per_epoch_tau[str(i + 2)] = tau_val  # epoch = i+2 (1st tau compares epoch 1 vs 2)

    return {
        "benchmark_id": benchmark_id,
        "has_drift": ground_truth["has_drift"],
        "injection_epoch": ground_truth["injection_epoch"],
        "injection_type": ground_truth.get("injection_type"),
        "architecture": arch_name,
        "seed": seed,
        "detected_epochs_tau": detected_epochs_tau,
        "detected_epochs_psi": detected_epochs_psi,
        "tau_trajectory": tau_trajectory,
        "psi_trajectory": psi_trajectory,
        "per_epoch_tau": per_epoch_tau,
        "n_critical_moments_tau": len(critical_moments),
        "n_detected_psi": len(detected_epochs_psi),
    }


def main():
    all_results: List[Dict] = []
    total = len(ARCHITECTURES) * 15 * len(SEEDS)
    completed = 0
    errors = []

    # Resume from checkpoint if exists
    checkpoint_path = OUTPUT_DIR / "drift_detection_raw.json"
    if checkpoint_path.exists():
        with open(checkpoint_path, encoding="utf-8") as f:
            ckpt = json.load(f)
        all_results = ckpt.get("results", [])
        errors = ckpt.get("errors", [])
        completed = len(all_results)
        print(f"Resumed from checkpoint: {completed} results already saved")

    print(f"Device: {DEVICE}")
    print(f"Total experiments: {total}")
    print("=" * 60)

    completed_count = 0
    total_count = 0
    for arch_name, arch_class in ARCHITECTURES.items():
        for seed in SEEDS:
            for i in range(1, 16):
                total_count += 1
                if i <= 10:
                    benchmark_id = f"drift_{i:03d}"
                else:
                    benchmark_id = f"control_{i - 10:03d}"

                # Skip if already completed
                if any(
                    r["benchmark_id"] == benchmark_id
                    and r["architecture"] == arch_name
                    and r["seed"] == seed
                    for r in all_results
                ):
                    completed_count += 1
                    continue

                completed_count += 1
                print(f"    [{completed_count}/{total}] {arch_name} seed={seed} {benchmark_id} ...", end=" ", flush=True)
                try:
                    df, ground_truth = load_benchmark(benchmark_id)
                    result = run_single_experiment(
                        benchmark_id, ground_truth, arch_name, arch_class, seed
                    )
                    all_results.append(result)
                    print("OK")
                except Exception as e:
                    print(f"ERROR: {e}")
                    import traceback
                    traceback.print_exc()
                    errors.append({"benchmark_id": benchmark_id, "seed": seed, "architecture": arch_name, "error": str(e)})

                # Save checkpoint every 15 runs
                if completed_count % 15 == 0:
                    _save_checkpoint(all_results, errors, total, DEVICE)

    _save_checkpoint(all_results, errors, total, DEVICE)
    print(f"\n{'=' * 60}")
    print(f"Done: {len(all_results)}/{total} completed, {len(errors)} errors")
    print(f"Results saved to {checkpoint_path}")


def _save_checkpoint(all_results, errors, total, device):
    out_path = OUTPUT_DIR / "drift_detection_raw.json"
    output = {
        "config": {
            "n_architectures": len(ARCHITECTURES),
            "architectures": list(ARCHITECTURES.keys()),
            "n_benchmarks": 15,
            "n_seeds": len(SEEDS),
            "seeds": SEEDS,
            "n_epochs": N_EPOCHS,
            "batch_size": BATCH_SIZE,
            "val_size": VAL_SIZE,
            "device": device,
        },
        "results": all_results,
        "errors": errors,
        "n_total": total,
        "n_completed": len(all_results),
        "n_errors": len(errors),
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, cls=NumpyEncoder)
    print(f"\n  Checkpoint saved ({len(all_results)}/{total})")


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, (np.ndarray,)):
            return obj.tolist()
        return super().default(obj)


if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.WARNING)
    main()
