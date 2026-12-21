"""
Run FairCanary baseline (prediction distribution divergence) for 225 runs.
This runs incredibly fast because it skips SHAP computation.
"""
import json
import logging
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pytorch_architectures import ARCHITECTURES

SEEDS = [42, 123, 456, 789, 999]
N_EPOCHS = 20
BATCH_SIZE = 256
LR = 0.001
VAL_SIZE = 200

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_DIR = ROOT / "data" / "synthetic_drift"
OUTPUT_DIR = ROOT / "results"

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

def load_benchmark(benchmark_id: str) -> Tuple[pd.DataFrame, Dict]:
    bench_dir = BENCHMARK_DIR / benchmark_id
    df = pd.read_csv(bench_dir / "data.csv")
    with open(bench_dir / "ground_truth.json", encoding="utf-8") as f:
        ground_truth = json.load(f)
    return df, ground_truth

def run_single_experiment(benchmark_id: str, ground_truth: Dict, arch_name: str, arch_class, seed: int) -> Dict:
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)

    df, _ = load_benchmark(benchmark_id)
    feature_cols = [c for c in df.columns if c != "target"]
    X = df[feature_cols].values.astype(np.float32)
    y = df["target"].values.astype(np.float32)
    
    # Surrogate sensitive attribute (binary) based on raw feature_0
    sensitive = (df["feature_0"].values > 0).astype(int)

    scaler = StandardScaler()
    X = scaler.fit_transform(X)

    chunk_size = 1000
    X_val = X[:VAL_SIZE]
    s_val = sensitive[:VAL_SIZE]

    model = arch_class(input_dim=X.shape[1]).to(DEVICE)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = optim.Adam(model.parameters(), lr=LR)

    divergence_trajectory = []

    model.train()
    
    # 1. Pre-train on Chunk 1
    X_chunk0 = X[VAL_SIZE:chunk_size]
    y_chunk0 = y[VAL_SIZE:chunk_size]
    
    for _ in range(10):
        perm = np.random.permutation(len(X_chunk0))
        for start in range(0, len(X_chunk0), BATCH_SIZE):
            end = min(start + BATCH_SIZE, len(X_chunk0))
            X_b = torch.FloatTensor(X_chunk0[perm[start:end]]).to(DEVICE)
            y_b = torch.FloatTensor(y_chunk0[perm[start:end]]).to(DEVICE).unsqueeze(1)
            optimizer.zero_grad()
            loss = criterion(model(X_b), y_b)
            loss.backward()
            optimizer.step()
            
    # Record baseline divergence at "Epoch 1"
    model.eval()
    with torch.no_grad():
        preds = torch.sigmoid(model(torch.FloatTensor(X_val).to(DEVICE))).cpu().numpy().flatten()
        mask_g1 = (s_val == 1)
        mask_g0 = (s_val == 0)
        div = abs(preds[mask_g1].mean() - preds[mask_g0].mean()) if (mask_g1.sum() > 0 and mask_g0.sum() > 0) else 0.0
        divergence_trajectory.append(float(div))
    model.train()
    
    # 2. Online training loop for Chunks 2 to 5
    for epoch_idx in range(1, 5):
        start_idx = epoch_idx * chunk_size
        end_idx = (epoch_idx + 1) * chunk_size
        X_chunk = X[start_idx:end_idx]
        y_chunk = y[start_idx:end_idx]
        
        perm = np.random.permutation(len(X_chunk))
        for start in range(0, len(X_chunk), BATCH_SIZE):
            end = min(start + BATCH_SIZE, len(X_chunk))
            X_b = torch.FloatTensor(X_chunk[perm[start:end]]).to(DEVICE)
            y_b = torch.FloatTensor(y_chunk[perm[start:end]]).to(DEVICE).unsqueeze(1)
            optimizer.zero_grad()
            loss = criterion(model(X_b), y_b)
            loss.backward()
            optimizer.step()

        # Compute FairCanary divergence at epoch end
        model.eval()
        with torch.no_grad():
            preds = torch.sigmoid(model(torch.FloatTensor(X_val).to(DEVICE))).cpu().numpy().flatten()
            div = abs(preds[mask_g1].mean() - preds[mask_g0].mean()) if (mask_g1.sum() > 0 and mask_g0.sum() > 0) else 0.0
            divergence_trajectory.append(float(div))
        model.train()

    # Detect critical moments (change in divergence > threshold)
    # FairCanary typically looks for sudden spikes in divergence.
    # We use a threshold of 0.05
    detected_epochs = []
    for i in range(1, len(divergence_trajectory)):
        delta = abs(divergence_trajectory[i] - divergence_trajectory[i-1])
        if delta > 0.05:
            detected_epochs.append(i + 1)

    return {
        "benchmark_id": benchmark_id,
        "has_drift": ground_truth["has_drift"],
        "architecture": arch_name,
        "seed": seed,
        "detected_epochs_faircanary": detected_epochs,
        "divergence_trajectory": divergence_trajectory,
        "n_detected_faircanary": len(detected_epochs)
    }

def main():
    all_results = []
    total = len(ARCHITECTURES) * 15 * len(SEEDS)
    completed = 0

    print(f"Device: {DEVICE}")
    print(f"Total experiments: {total}")
    print("=" * 60)

    for arch_name, arch_class in ARCHITECTURES.items():
        for seed in SEEDS:
            for i in range(1, 16):
                benchmark_id = f"drift_{i:03d}" if i <= 10 else f"control_{i - 10:03d}"
                completed += 1
                print(f"\r    [{completed}/{total}] {arch_name} seed={seed} {benchmark_id} ...", end="", flush=True)
                
                df, ground_truth = load_benchmark(benchmark_id)
                res = run_single_experiment(benchmark_id, ground_truth, arch_name, arch_class, seed)
                all_results.append(res)
    
    out_path = OUTPUT_DIR / "faircanary_raw.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2)
    print(f"\nDone! Saved to {out_path}")

if __name__ == "__main__":
    main()
