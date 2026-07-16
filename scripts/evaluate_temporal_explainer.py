import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

# Add backend/src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "src"))

from core.temporal_explainer import TemporalExplainer
from core.drift_baselines import calculate_multivariate_psi

warnings.filterwarnings("ignore")

SEED = 42
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "synthetic_drift"
CHUNK_SIZE = 1000
N_EPOCHS = 5

def evaluate_dataset(bench_dir: Path) -> Dict:
    df = pd.read_csv(bench_dir / "data.csv")
    with open(bench_dir / "ground_truth.json", "r") as f:
        ground_truth = json.load(f)
        
    feature_cols = [c for c in df.columns if c.startswith("feature_")]
    X_all = df[feature_cols].values
    y_all = df["target"].values
    
    explainer = TemporalExplainer()
    
    psi_scores = []
    
    # We will track the model sequentially
    for epoch in range(1, N_EPOCHS + 1):
        # Data for this epoch
        end_idx = epoch * CHUNK_SIZE
        X_cum = X_all[:end_idx]
        y_cum = y_all[:end_idx]
        
        # Current chunk vs previous chunk for PSI
        if epoch > 1:
            start_curr = (epoch - 1) * CHUNK_SIZE
            X_curr_chunk = X_all[start_curr:end_idx]
            X_prev_chunk = X_all[start_curr - CHUNK_SIZE:start_curr]
            
            df_curr = pd.DataFrame(X_curr_chunk, columns=feature_cols)
            df_prev = pd.DataFrame(X_prev_chunk, columns=feature_cols)
            psi_max = calculate_multivariate_psi(df_prev, df_curr, buckets=10)
            psi_scores.append(psi_max)
        else:
            psi_scores.append(0.0)
            
        scaler = StandardScaler()
        X_cum_s = scaler.fit_transform(X_cum)
        
        clf = LogisticRegression(max_iter=1000, random_state=SEED)
        clf.fit(X_cum_s, y_cum)
        
        # Sample for explanation
        X_sample = pd.DataFrame(X_cum_s, columns=feature_cols).sample(n=min(100, len(X_cum_s)), random_state=SEED)
        
        explainer.track_epoch(clf, X_sample, epoch, explainer_type='linear')
        
    # Extract moments
    detected_epochs_tau = [m['epoch'] for m in explainer.critical_moments]
    for moment in explainer.critical_moments:
        print(f"  Detected tau < 0.70 at epoch {moment['epoch']} (tau={moment.get('tau')})")
    
    # Determine PSI detected epochs (Threshold > 0.2)
    detected_epochs_psi = [epoch + 1 for epoch, psi in enumerate(psi_scores) if psi > 0.2]
    
    result = {
        "benchmark_id": ground_truth["benchmark_id"],
        "has_drift": ground_truth["has_drift"],
        "injection_epoch": ground_truth.get("injection_epoch"),
        "detected_epochs_tau": detected_epochs_tau,
        "detected_epochs_psi": detected_epochs_psi,
        "psi_scores": psi_scores,
    }
    
    return result

def calculate_metrics(results: List[Dict], method: str) -> Dict:
    tp, fp, fn, tn = 0, 0, 0, 0
    
    detected_key = f"detected_epochs_{method}"
    
    for res in results:
        has_drift = res["has_drift"]
        inj_epoch = res["injection_epoch"]
        detected = res[detected_key]
        
        if has_drift:
            # True Positive if it detects at inj_epoch or inj_epoch + 1
            if inj_epoch in detected or (inj_epoch + 1) in detected or (inj_epoch - 1) in detected:
                tp += 1
            else:
                fn += 1
            
            # False Positives for detections far from injection
            valid_detections = {inj_epoch, inj_epoch + 1, inj_epoch - 1}
            false_alarms = set(detected) - valid_detections
            fp += len(false_alarms)
        else:
            # Control dataset
            if len(detected) > 0:
                fp += len(detected)
            else:
                tn += 1
                
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
    
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn
    }

def main():
    if not DATA_DIR.exists():
        print("Data directory not found. Run generation first.")
        sys.exit(1)
        
    benchmarks = [d for d in DATA_DIR.iterdir() if d.is_dir()]
    results = []
    
    for bench_dir in benchmarks:
        if not (bench_dir / "data.csv").exists():
            continue
        print(f"Evaluating {bench_dir.name}...")
        res = evaluate_dataset(bench_dir)
        results.append(res)
        
    tau_metrics = calculate_metrics(results, "tau")
    psi_metrics = calculate_metrics(results, "psi")
    
    print("\n--- RESULTS ---")
    print(f"Temporal Explainer (Kendall-Tau): Precision={tau_metrics['precision']}, Recall={tau_metrics['recall']}, F1={tau_metrics['f1']}")
    print(f"PSI Baseline: Precision={psi_metrics['precision']}, Recall={psi_metrics['recall']}, F1={psi_metrics['f1']}")
    
    with open(DATA_DIR / "evaluation_results.json", "w") as f:
        json.dump({
            "tau": tau_metrics,
            "psi": psi_metrics,
            "raw_results": results
        }, f, indent=2)

if __name__ == "__main__":
    main()
