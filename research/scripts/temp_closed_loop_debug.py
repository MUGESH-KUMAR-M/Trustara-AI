import sys
import os
sys.path.insert(0, os.path.abspath('scripts'))
from run_closed_loop import run_experiment, BENCHMARK_DIR, load_benchmark
import torch
import numpy as np

bench = 'drift_001'
seed = 42

print(f'Running closed-loop debug on {bench}, seed {seed}...')
df, _ = load_benchmark(bench)
print(f'Total dataset size: {len(df)}')
print(f'Target class distribution: {df["target"].value_counts().to_dict()}')

import run_closed_loop as rcl
original_compute_metrics = rcl.compute_metrics

def debug_compute_metrics(model, X_test, y_test, sens_test):
    model.eval()
    with torch.no_grad():
        logits = model(X_test).squeeze()
        preds = torch.sigmoid(logits).cpu().numpy()
        preds_bin = (preds > 0.5).astype(int)
        
    y_test_np = y_test.cpu().numpy().squeeze()
    sens_np = sens_test.cpu().numpy()
    
    p_s0 = np.mean(preds_bin[sens_np == 0])
    p_s1 = np.mean(preds_bin[sens_np == 1])
    di = p_s0 / p_s1 if p_s1 > 0 else 0.0
    di = min(di, 1/di) if di > 0 else 0.0
    
    print('\n--- METRICS DEBUG ---')
    print(f'Test Set Size: {len(y_test_np)}')
    print(f'Target Positive Rate: {np.mean(y_test_np):.4f}')
    print(f'Model Positive Prediction Rate: {np.mean(preds_bin):.4f}')
    print(f'Predictions == 1 total: {np.sum(preds_bin)}')
    print(f'Group S=0 Prediction Rate: {p_s0:.4f} (N={np.sum(sens_np == 0)})')
    print(f'Group S=1 Prediction Rate: {p_s1:.4f} (N={np.sum(sens_np == 1)})')
    print(f'Active Mask sum: {model.feature_mask.sum().item()} / {model.feature_mask.numel()}')
    print('---------------------\n')
    
    return original_compute_metrics(model, X_test, y_test, sens_test)

rcl.compute_metrics = debug_compute_metrics

rcl.run_experiment(bench, seed)
