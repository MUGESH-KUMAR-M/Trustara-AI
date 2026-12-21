"""
Evaluate drift-detection results with rigorous out-of-sample methodology.
Splits data into selection (for threshold tuning) and held-out (for reporting).
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

RESULTS_DIR = ROOT / "results"
OUTPUT_DIR = ROOT / "results"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Dataset split logic will be dynamic via GroupShuffleSplit in main()

# Sweep ranges
TAU_THRESHOLDS = [round(t, 2) for t in np.arange(0.10, 0.96, 0.05)]
PSI_THRESHOLDS = [round(t, 2) for t in np.arange(0.01, 1.01, 0.05)]

def load_raw_results() -> List[Dict]:
    path = RESULTS_DIR / "drift_detection_raw.json"
    if not path.exists():
        raise FileNotFoundError(f"Run run_drift_detection.py first — missing {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    results = data["results"]
    
    fc_path = RESULTS_DIR / "faircanary_raw.json"
    if fc_path.exists():
        with open(fc_path, encoding="utf-8") as f:
            fc_data = json.load(f)
        fc_map = {(r["benchmark_id"], r["architecture"], r["seed"]): r.get("detected_epochs_faircanary", []) for r in fc_data}
        for r in results:
            key = (r["benchmark_id"], r["architecture"], r["seed"])
            r["detected_epochs_faircanary"] = fc_map.get(key, [])
            
    return results, data.get("config", {})

def evaluate_run(
    has_drift: bool,
    injection_epoch: int,
    detected_epochs: List[int]
) -> Tuple[bool, bool, bool]:
    """Returns (true_positive, false_positive, false_negative)."""
    if has_drift and injection_epoch is not None:
        if any(abs(d - injection_epoch) <= 1 for d in detected_epochs):
            return (True, False, False)
        else:
            if len(detected_epochs) > 0:
                return (False, True, False)
            return (False, False, True)
    else:
        if len(detected_epochs) > 0:
            return (False, True, False)
        return (False, False, False)

def compute_metrics(
    results: List[Dict], threshold: float, key: str
) -> Dict:
    """Compute precision, recall, F1 across all runs for a given threshold."""
    tp = fp = fn = tn = 0

    for r in results:
        if key == "tau":
            detected = []
            for epoch_str, tau_val in r.get("per_epoch_tau", {}).items():
                if tau_val < threshold:
                    detected.append(int(epoch_str))
        elif key == "psi":
            detected = [i + 2 for i, psi_val in enumerate(r.get("psi_trajectory", [])) if psi_val > threshold]
        else:
            detected = r.get("detected_epochs_faircanary", [])

        is_tp, is_fp, is_fn = evaluate_run(r["has_drift"], r["injection_epoch"], detected)
        if is_tp: tp += 1
        elif is_fp: fp += 1
        elif is_fn: fn += 1
        else: tn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    
    tpr = recall
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    youden_j = tpr - fpr

    return {
        "threshold": threshold,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "fpr": fpr,
        "youden_j": youden_j
    }

def compute_fpr(results: List[Dict], threshold: float, key: str) -> float:
    """Compute False Positive Rate specifically on negative controls."""
    neg_controls = [r for r in results if not r["has_drift"]]
    if not neg_controls: return 0.0
    fp = 0
    for r in neg_controls:
        if key == "tau":
            detected = [int(ep) for ep, tv in r.get("per_epoch_tau", {}).items() if tv < threshold]
        elif key == "psi":
            detected = [i + 2 for i, psi_val in enumerate(r.get("psi_trajectory", [])) if psi_val > threshold]
        else:
            detected = r.get("detected_epochs_faircanary", [])
        if len(detected) > 0:
            fp += 1
    return fp / len(neg_controls)

def wilcoxon_comparison(results: List[Dict], tau_thresh: float, psi_thresh: float) -> Dict:
    """Paired Wilcoxon signed-rank test on held-out set (per-stream aggregate)."""
    from collections import defaultdict
    stream_results = defaultdict(list)
    for r in results:
        stream_results[r["benchmark_id"]].append(r)
        
    tau_f1_scores = []
    psi_f1_scores = []
    fc_f1_scores = []

    for stream_id, runs in stream_results.items():
        stream_tau_f1s = []
        stream_psi_f1s = []
        stream_fc_f1s = []
        
        for r in runs:
            detected_tau = [int(ep) for ep, tv in r.get("per_epoch_tau", {}).items() if tv < tau_thresh]
            detected_psi = [i + 2 for i, psi_val in enumerate(r.get("psi_trajectory", [])) if psi_val > psi_thresh]
            detected_fc = r.get("detected_epochs_faircanary", [])

            def run_f1(detected, r_data=r):
                is_tp, is_fp, is_fn = evaluate_run(r_data["has_drift"], r_data["injection_epoch"], detected)
                tp = int(is_tp); fp = int(is_fp); fn = int(is_fn)
                p = tp / (tp + fp) if (tp + fp) > 0 else 1.0 if tp > 0 else 0.0
                rec = tp / (tp + fn) if (tp + fn) > 0 else 1.0 if tp > 0 else 0.0
                return 2 * p * rec / (p + rec) if (p + rec) > 0 else 0.0

            stream_tau_f1s.append(run_f1(detected_tau))
            stream_psi_f1s.append(run_f1(detected_psi))
            stream_fc_f1s.append(run_f1(detected_fc))
            
        tau_f1_scores.append(np.mean(stream_tau_f1s))
        psi_f1_scores.append(np.mean(stream_psi_f1s))
        fc_f1_scores.append(np.mean(stream_fc_f1s))

    tau_arr = np.array(tau_f1_scores)
    psi_arr = np.array(psi_f1_scores)
    fc_arr = np.array(fc_f1_scores)
    
    diff_psi = tau_arr - psi_arr
    diff_fc = tau_arr - fc_arr

    mean_tau_f1 = float(np.mean(tau_arr))
    mean_psi_f1 = float(np.mean(psi_arr))
    mean_fc_f1 = float(np.mean(fc_arr))
    
    def do_wilcoxon(diff):
        nonzero_mask = np.abs(diff) > 1e-10
        if nonzero_mask.sum() >= 5:
            stat, p_value = wilcoxon(diff[nonzero_mask])
        elif nonzero_mask.sum() > 0:
            stat, p_value = wilcoxon(diff[nonzero_mask], method="exact")
        else:
            stat, p_value = 0.0, 1.0
        return stat, p_value

    stat_psi, p_value_psi = do_wilcoxon(diff_psi)
    stat_fc, p_value_fc = do_wilcoxon(diff_fc)

    return {
        "n_runs": len(tau_arr),
        "mean_tau_f1": mean_tau_f1,
        "mean_psi_f1": mean_psi_f1,
        "mean_fc_f1": mean_fc_f1,
        "effect_size_tau_vs_psi": mean_tau_f1 - mean_psi_f1,
        "effect_size_tau_vs_fc": mean_tau_f1 - mean_fc_f1,
        "wilcoxon_psi_p_value": p_value_psi,
        "wilcoxon_fc_p_value": p_value_fc,
    }

def main():
    results, config = load_raw_results()
    
    from sklearn.model_selection import GroupShuffleSplit
    gss = GroupShuffleSplit(n_splits=1, test_size=10/15, random_state=42)
    X = np.zeros(len(results))
    groups = [r["benchmark_id"] for r in results]
    
    sel_idx, held_idx = next(gss.split(X, groups=groups))
    sel_results = [results[i] for i in sel_idx]
    held_results = [results[i] for i in held_idx]

    print(f"Total Runs: {len(results)}")
    print(f"Selection Set (Tuning): {len(sel_results)} runs")
    print(f"Held-out Set (Reporting): {len(held_results)} runs")

    # Tune Tau
    best_tau_metric = -999.0
    best_tau = None
    for t in TAU_THRESHOLDS:
        m = compute_metrics(sel_results, t, "tau")
        print(f"TAU {t:.2f} -> J: {m['youden_j']:.4f}, TPR: {m['recall']:.4f}, FPR: {m['fpr']:.4f}")
        if m["youden_j"] > best_tau_metric:
            best_tau_metric = m["youden_j"]
            best_tau = t
            
    # Tune PSI
    best_psi_metric = -999.0
    best_psi = None
    for t in PSI_THRESHOLDS:
        m = compute_metrics(sel_results, t, "psi")
        print(f"PSI {t:.2f} -> J: {m['youden_j']:.4f}, TPR: {m['recall']:.4f}, FPR: {m['fpr']:.4f}")
        if m["youden_j"] > best_psi_metric:
            best_psi_metric = m["youden_j"]
            best_psi = t

    # Final metrics for display
    tau_m = compute_metrics(sel_results, best_tau, "tau")
    psi_m = compute_metrics(sel_results, best_psi, "psi")

    print(f"\n--- THRESHOLD TUNING (SELECTION SET) ---")
    print(f"Optimal Kendall-tau Threshold: {best_tau} (F1: {tau_m['f1']:.4f})")
    print(f"Optimal PSI Threshold: {best_psi} (F1: {psi_m['f1']:.4f})")

    # Evaluate on Held-out Set
    eval_tau = compute_metrics(held_results, best_tau, "tau")
    eval_tau["fpr_negative_controls"] = compute_fpr(held_results, best_tau, "tau")
    
    eval_psi = compute_metrics(held_results, best_psi, "psi")
    eval_psi["fpr_negative_controls"] = compute_fpr(held_results, best_psi, "psi")
    
    eval_fc = compute_metrics(held_results, 0.05, "faircanary")  # Faircanary uses hardcoded peak det logic
    eval_fc["fpr_negative_controls"] = compute_fpr(held_results, 0.05, "faircanary")

    print(f"\n--- HELD-OUT EVALUATION (UNBIASED REPORTING) ---")
    print(f"Kendall-tau (tau={best_tau}):")
    print(f"  Precision: {eval_tau['precision']:.4f}, Recall: {eval_tau['recall']:.4f}, F1: {eval_tau['f1']:.4f}")
    print(f"  False Positive Rate (Negative Controls): {eval_tau['fpr_negative_controls']:.4f}")
    
    print(f"\nPSI (thresh={best_psi}):")
    print(f"  Precision: {eval_psi['precision']:.4f}, Recall: {eval_psi['recall']:.4f}, F1: {eval_psi['f1']:.4f}")
    print(f"  False Positive Rate (Negative Controls): {eval_psi['fpr_negative_controls']:.4f}")
    
    print(f"\nFairCanary-style (baseline):")
    print(f"  Precision: {eval_fc['precision']:.4f}, Recall: {eval_fc['recall']:.4f}, F1: {eval_fc['f1']:.4f}")

    # Wilcoxon on Held-out
    wilcox = wilcoxon_comparison(held_results, best_tau, best_psi)
    print(f"\n--- STATISTICAL SIGNIFICANCE (HELD-OUT SET) ---")
    print(f"Mean Kendall-tau F1: {wilcox['mean_tau_f1']:.4f}")
    print(f"Mean PSI F1:         {wilcox['mean_psi_f1']:.4f}")
    print(f"Mean FairCanary F1:  {wilcox['mean_fc_f1']:.4f}")
    
    print(f"\nTau vs PSI:")
    print(f"  Effect Size (Tau - PSI): {wilcox['effect_size_tau_vs_psi']:.4f}")
    print(f"  p-value:                 {wilcox['wilcoxon_psi_p_value']:.6f}")
    if wilcox['wilcoxon_psi_p_value'] < 0.05:
        winner = "Kendall-tau" if wilcox['effect_size_tau_vs_psi'] > 0 else "PSI"
        print(f"  Verdict:                 {winner} wins significantly")
    else:
        print(f"  Verdict:                 Statistically indistinguishable")

    print(f"\nTau vs FairCanary:")
    print(f"  Effect Size (Tau - FC): {wilcox['effect_size_tau_vs_fc']:.4f}")
    print(f"  p-value:                {wilcox['wilcoxon_fc_p_value']:.6f}")
    if wilcox['wilcoxon_fc_p_value'] < 0.05:
        winner = "Kendall-tau" if wilcox['effect_size_tau_vs_fc'] > 0 else "FairCanary"
        print(f"  Verdict:                {winner} wins significantly")
    else:
        print(f"  Verdict:                Statistically indistinguishable")

if __name__ == "__main__":
    main()
