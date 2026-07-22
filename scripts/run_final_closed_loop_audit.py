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

from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from src.utils.benchmark_datasets import load_dataset
class SimpleMLP(nn.Module):
    def __init__(self, input_dim: int = 15):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )
        self.feature_mask = nn.Parameter(torch.ones(input_dim), requires_grad=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x * self.feature_mask)

def chunk_dataframe(df, n_chunks=5):
    chunk_size = len(df) // n_chunks
    chunks = []
    for i in range(n_chunks):
        start = i * chunk_size
        end = (i + 1) * chunk_size if i < n_chunks - 1 else len(df)
        chunks.append(df.iloc[start:end].copy())
    return chunks

def run_experiment(df_chunks, target_col, sensitive_col, seed=42):
    torch.manual_seed(seed)
    np.random.seed(seed)
    
    df_train_base = pd.concat(df_chunks[:2])
    X_train = df_train_base.drop(columns=[target_col]).values
    y_train = df_train_base[target_col].values
    
    input_dim = X_train.shape[1]
    
    model_passive = SimpleMLP(input_dim)
    opt_pass = optim.Adam(model_passive.parameters(), lr=0.01)
    crit = nn.BCEWithLogitsLoss()
    
    X_t = torch.FloatTensor(X_train)
    y_t = torch.FloatTensor(y_train).unsqueeze(1)
    
    for _ in range(50):
        opt_pass.zero_grad()
        out = model_passive(X_t)
        loss = crit(out, y_t)
        loss.backward()
        opt_pass.step()
        
    import copy
    model_active = clone_model(model_passive)
    opt_act = optim.Adam(model_active.parameters(), lr=0.01)
    
    df_chunk_4 = df_chunks[3]
    X_4 = df_chunk_4.drop(columns=[target_col]).values
    y_4 = df_chunk_4[target_col].values
    X_4_t = torch.FloatTensor(X_4)
    y_4_t = torch.FloatTensor(y_4).unsqueeze(1)
    
    for _ in range(20):
        opt_pass.zero_grad()
        out = model_passive(X_4_t)
        loss = crit(out, y_4_t)
        loss.backward()
        opt_pass.step()
        
    ffe = FairFeatureEngineer()
    res = ffe.select_fair_features(df_chunk_4, target=target_col, sensitive_attribute=sensitive_col)
    
    skipped = res["summary"].get("skipped_due_to_small_n", False)
    if not skipped:
        selected = res['selected_features']
        cols = list(df_chunk_4.drop(columns=[target_col]).columns)
        mask = torch.zeros(input_dim)
        for i, col in enumerate(cols):
            if col in selected or col == sensitive_col:
                mask[i] = 1.0
        model_active.feature_mask.copy_(mask)
        
    for _ in range(20):
        opt_act.zero_grad()
        out = model_active(X_4_t)
        loss = crit(out, y_4_t)
        loss.backward()
        opt_act.step()
        
    df_chunk_5 = df_chunks[4]
    X_5 = df_chunk_5.drop(columns=[target_col]).values
    y_5 = df_chunk_5[target_col].values
    sens_5 = df_chunk_5[sensitive_col].values
    
    X_5_t = torch.FloatTensor(X_5)
    
    def eval_fairness(model):
        model.eval()
        with torch.no_grad():
            preds = (model(X_5_t).numpy() > 0.5).astype(int).flatten()
            
        groups = np.unique(sens_5)
        rates = []
        for g in groups:
            mask = (sens_5 == g)
            if mask.sum() > 0:
                rates.append(preds[mask].mean())
        if len(rates) == 2:
            di = min(rates) / max(rates) if max(rates) > 0 else 1.0
        else:
            di = 1.0
        return di

    return eval_fairness(model_passive), eval_fairness(model_active), skipped

def clone_model(model):
    new_model = SimpleMLP(model.net[0].in_features)
    new_model.load_state_dict(model.state_dict())
    return new_model

if __name__ == "__main__":
    results = {}
    seeds = [42, 100, 999, 1234, 5678]
    
    datasets = [f"drift_{i:03d}" for i in range(1, 6)] + ['adult', 'compas']
    
    all_pass_di = []
    all_act_di = []
    
    total_skipped = 0
    total_fired = 0
    
    for ds in datasets:
        print(f"--- Evaluating {ds} ---")
        di_pass_list = []
        di_act_list = []
        skipped_count = 0
        fired_count = 0
        
        if ds.startswith("drift"):
            df = pd.read_parquet(f"data/large_synthetic_drift/{ds}/data.parquet")
            target_col = 'target'
            sensitive_col = 'feature_0'
            chunks = chunk_dataframe(df)
        else:
            df, target_col, sensitive_col = load_dataset(ds)
            df = df.sample(frac=1, random_state=42).reset_index(drop=True)
            chunks = chunk_dataframe(df)
            
        for seed in seeds:
            pass_di, act_di, skipped = run_experiment(chunks, target_col, sensitive_col, seed)
            di_pass_list.append(pass_di)
            di_act_list.append(act_di)
            all_pass_di.append(pass_di)
            all_act_di.append(act_di)
            
            if skipped:
                skipped_count += 1
                total_skipped += 1
            else:
                fired_count += 1
                total_fired += 1
            
        mean_pass = np.mean(di_pass_list)
        std_pass = np.std(di_pass_list)
        mean_act = np.mean(di_act_list)
        std_act = np.std(di_act_list)
        
        results[ds] = {
            "passive": f"{mean_pass:.3f} ± {std_pass:.3f}",
            "active": f"{mean_act:.3f} ± {std_act:.3f}",
            "skipped": skipped_count,
            "fired": fired_count
        }
        
        print(f"Interventions Fired: {fired_count}, Skipped: {skipped_count}")
        print(f"Passive DI: {results[ds]['passive']}")
        print(f"Active DI:  {results[ds]['active']}")
        
    stat, pval = wilcoxon(all_pass_di, all_act_di) if np.std(np.array(all_act_di) - np.array(all_pass_di)) > 0 else (0, 1.0)
    
    mean_all_pass = np.mean(all_pass_di)
    mean_all_act = np.mean(all_act_di)
    print("\n=== FINAL OVERALL === ")
    print(f"N pairs = {len(all_pass_di)}")
    print(f"Total Fired = {total_fired}, Total Skipped = {total_skipped}")
    print(f"Passive Mean DI: {mean_all_pass:.3f}")
    print(f"Active Mean DI:  {mean_all_act:.3f}")
    print(f"p-value:         {pval:.4f}")
