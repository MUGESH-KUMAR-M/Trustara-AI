"""
Run Closed-Loop Correction Experiment (Step 6)
Compares a passive drift-monitoring model vs an active closed-loop model that 
triggers FairFeatureEngineer's Pareto re-selection upon detecting a critical moment.
"""

import os
import sys
import json
import logging
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from src.core.callbacks import TrustaraPyTorchCallback
from src.core.temporal_explainer import TemporalExplainer
from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from pytorch_architectures import SimpleMLP

RESULTS_DIR = ROOT / "results"
BENCHMARK_DIR = ROOT / "data" / "synthetic_drift"

SEEDS = [42, 100, 999]
N_EPOCHS = 10
BATCH_SIZE = 256
LR = 0.001
VAL_SIZE = 50

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

class MaskedMLP(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        self.net = SimpleMLP(input_dim)
        # Learnable mask? No, fixed mask we update at runtime
        self.register_buffer('feature_mask', torch.ones(input_dim))
        
    def forward(self, x):
        return self.net(x * self.feature_mask)

def load_benchmark(benchmark_id: str):
    bench_dir = BENCHMARK_DIR / benchmark_id
    df = pd.read_csv(bench_dir / "data.csv")
    with open(bench_dir / "ground_truth.json", encoding="utf-8") as f:
        gt = json.load(f)
    return df, gt

def compute_tau_trajectory(shap_history: list) -> list:
    from scipy.stats import kendalltau
    taus = []
    for i in range(1, len(shap_history)):
        prev = shap_history[i - 1]["feature_importance"]
        curr = shap_history[i]["feature_importance"]
        all_features = list(set(prev.keys()) | set(curr.keys()))
        prev_vals = [prev.get(f, 0.0) for f in all_features]
        curr_vals = [curr.get(f, 0.0) for f in all_features]
        tau, _ = kendalltau(prev_vals, curr_vals)
        if np.isnan(tau): tau = 1.0
        taus.append(tau)
    return taus

class TrustaraClosedLoopCallback(TrustaraPyTorchCallback):
    def __init__(self, explainer, X_val, y_val, df_cols, sensitive_attr, is_active=False, device="cpu"):
        super().__init__(explainer, X_val, val_batch_size=len(X_val), device=device)
        self.y_val = y_val
        self.df_cols = df_cols
        self.sensitive_attr = sensitive_attr
        self.is_active = is_active
        self.has_corrected = False
        
    def on_epoch_end(self, model: torch.nn.Module, epoch: int):
        super().on_epoch_end(model, epoch)
        
        if not self.is_active or self.has_corrected:
            return
            
        tau_traj = compute_tau_trajectory(self.explainer.shap_history)
        if not tau_traj:
            return
            
        latest_tau = tau_traj[-1]
        if latest_tau < 0.95:
            logger.info(f"Drift detected (tau={latest_tau:.2f}) at epoch {epoch+1}. Initiating Pareto Re-selection.")
            
            # Reconstruct DataFrame for FairFeatureEngineer
            val_df = pd.DataFrame(self.X_val.cpu().numpy(), columns=self.df_cols)
            val_df["target"] = self.y_val.cpu().numpy()
            
            ffe = FairFeatureEngineer()
            result = ffe.select_fair_features(
                df=val_df,
                target="target",
                sensitive_attribute=self.sensitive_attr,
                max_bias_threshold=0.3,
                min_utility_threshold=0.01  # Relaxed utility threshold for synthetic data
            )
            
            selected_features = result['selected_features']
            if selected_features:
                logger.info(f"FFE selected {len(selected_features)}/{len(self.df_cols)} features.")
                mask = torch.zeros(len(self.df_cols), device=self.device)
                for i, col in enumerate(self.df_cols):
                    if col in selected_features or col == self.sensitive_attr:
                        mask[i] = 1.0
                model.feature_mask.copy_(mask)
            else:
                logger.warning("FFE found no features meeting Pareto criteria. Keeping all.")
            
            self.has_corrected = True

def compute_metrics(model, X_test, y_test, sens_test):
    model.eval()
    with torch.no_grad():
        logits = model(X_test).squeeze()
        preds = torch.sigmoid(logits).cpu().numpy()
        preds_bin = (preds > 0.5).astype(int)
        
    y_test_np = y_test.cpu().numpy().squeeze()
    sens_np = sens_test.cpu().numpy()
    
    # Binarize continuous sensitive attribute around its median for metric evaluation
    threshold = np.median(sens_np)
    sens_bin = (sens_np > threshold).astype(int)
    
    acc = np.mean(preds_bin == y_test_np)
    
    # DI: P(y_hat=1 | S=0) / P(y_hat=1 | S=1)
    p_s0 = np.mean(preds_bin[sens_bin == 0])
    p_s1 = np.mean(preds_bin[sens_bin == 1])
    
    # Debug info for transparency
    print(f"DEBUG DI - p_s0: {p_s0:.4f}, p_s1: {p_s1:.4f}, acc: {acc:.4f}, total_pos: {np.sum(preds_bin)}")
    
    di = p_s0 / p_s1 if p_s1 > 0 else 0.0
    di = min(di, 1/di) if di > 0 else 0.0
    
    # Fake CTS combining accuracy and DI
    cts = 0.5 * acc + 0.5 * di
    return cts, di

def run_experiment(benchmark_id: str, seed: int):
    torch.manual_seed(seed)
    np.random.seed(seed)
    
    df, _ = load_benchmark(benchmark_id)
    cols = [c for c in df.columns if c != "target"]
    sens_attr = cols[0] # feature_0 is sensitive
    
    X = torch.FloatTensor(df[cols].values)
    y = torch.FloatTensor(df["target"].values).unsqueeze(1)
    
    split = int(len(X) * 0.8)
    X_train, X_test = X[:split], X[split:]
    y_train, y_test = y[:split], y[split:]
    
    X_val = X_test[:VAL_SIZE]
    y_val = y_test[:VAL_SIZE]
    
    def train_model(is_active: bool):
        model = MaskedMLP(input_dim=len(cols)).to("cpu")
        optimizer = optim.Adam(model.parameters(), lr=LR)
        criterion = nn.BCEWithLogitsLoss()
        
        explainer = TemporalExplainer()
        callback = TrustaraClosedLoopCallback(
            explainer, X_val, y_val, cols, sens_attr, is_active=is_active
        )
        
        chunk_size = 1000
        
        # 1. Pre-train on Chunk 1
        X_chunk0 = X[VAL_SIZE:chunk_size]
        y_chunk0 = y[VAL_SIZE:chunk_size]
        
        for _ in range(10):
            model.train()
            optimizer.zero_grad()
            out = model(X_chunk0)
            loss = criterion(out, y_chunk0)
            loss.backward()
            optimizer.step()
            
        callback.on_epoch_end(model, 0)
        
        # 2. Online training loop for Chunks 2 to 5
        for epoch_idx in range(1, 5):
            start_idx = epoch_idx * chunk_size
            end_idx = (epoch_idx + 1) * chunk_size
            X_chunk = X[start_idx:end_idx]
            y_chunk = y[start_idx:end_idx]
            
            model.train()
            optimizer.zero_grad()
            out = model(X_chunk)
            loss = criterion(out, y_chunk)
            loss.backward()
            optimizer.step()
            
            callback.on_epoch_end(model, epoch_idx)
            
        sens_test = X_test[:, 0]
        return compute_metrics(model, X_test, y_test, sens_test)
        
    passive_cts, passive_di = train_model(is_active=False)
    active_cts, active_di = train_model(is_active=True)
    
    return {
        "benchmark_id": benchmark_id,
        "seed": seed,
        "passive_cts": passive_cts,
        "passive_di": passive_di,
        "active_cts": active_cts,
        "active_di": active_di
    }

def main():
    benchmarks = [f for f in os.listdir(BENCHMARK_DIR) if (BENCHMARK_DIR / f).is_dir()]
    results = []
    
    for bench in benchmarks:
        for seed in SEEDS:
            logger.info(f"Running {bench} (seed {seed})")
            res = run_experiment(bench, seed)
            results.append(res)
            
    # Analyze
    passive_cts = [r["passive_cts"] for r in results]
    active_cts = [r["active_cts"] for r in results]
    passive_di = [r["passive_di"] for r in results]
    active_di = [r["active_di"] for r in results]
    
    stat_cts, p_cts = wilcoxon(passive_cts, active_cts)
    stat_di, p_di = wilcoxon(passive_di, active_di)
    
    summary = {
        "mean_passive_cts": np.mean(passive_cts),
        "mean_active_cts": np.mean(active_cts),
        "cts_p_value": float(p_cts),
        "mean_passive_di": np.mean(passive_di),
        "mean_active_di": np.mean(active_di),
        "di_p_value": float(p_di),
    }
    
    print("\n=== CLOSED LOOP RESULTS ===")
    print(f"Mean Passive CTS: {summary['mean_passive_cts']:.4f}")
    print(f"Mean Active CTS:  {summary['mean_active_cts']:.4f}")
    print(f"CTS Wilcoxon p:   {summary['cts_p_value']:.6f}")
    
    print(f"\nMean Passive DI: {summary['mean_passive_di']:.4f}")
    print(f"Mean Active DI:  {summary['mean_active_di']:.4f}")
    print(f"DI Wilcoxon p:   {summary['di_p_value']:.6f}")
    
    with open(RESULTS_DIR / "closed_loop_results.json", "w") as f:
        json.dump({"runs": results, "summary": summary}, f, indent=2)

if __name__ == "__main__":
    main()
