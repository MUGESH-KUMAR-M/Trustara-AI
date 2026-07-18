"""
Evaluate drift-detection results: threshold sweep, PSI baseline comparison,
significance test, and output tables / plots.

Steps 3-4 of Track 2:
  3. Score against ground truth (precision/recall/F1)
  4. PSI baseline comparison with Wilcoxon signed-rank test
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon
from scipy.stats import kendalltau as kt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

RESULTS_DIR = ROOT / "results"
OUTPUT_DIR = ROOT / "results"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Threshold sweep range
TAU_THRESHOLDS = [round(t, 2) for t in np.arange(0.30, 0.91, 0.05)]
PSI_THRESHOLD = 0.05  # standard PSI threshold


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
    detected_epochs: List[int],
    tau_threshold: float,
) -> Tuple[bool, bool, bool]:
    """
    Returns (true_positive, false_positive, false_negative).
    TP: injection occurred AND any detected epoch is within ±1 of injection.
    FP: no injection, but something was detected.
    FN: injection occurred, but nothing detected.
    """
    if has_drift and injection_epoch is not None:
        if any(abs(d - injection_epoch) <= 1 for d in detected_epochs):
            return (True, False, False)  # TP
        else:
            if len(detected_epochs) > 0:
                return (False, True, False)  # FP (wrong epoch)
            return (False, False, True)  # FN
    else:
        if len(detected_epochs) > 0:
            return (False, True, False)  # FP on control
        return (False, False, False)  # TN


def compute_metrics(
    results: List[Dict], tau_threshold: float, key: str = "tau"
) -> Dict:
    """
    Compute precision, recall, F1 across all runs for a given threshold.
    key='tau' -> uses detected_epochs_tau with tau_threshold re-evaluation
    key='psi' -> uses detected_epochs_psi with PSI_THRESHOLD
    """
    tp = fp = fn = tn = 0

    for r in results:
        if key == "tau":
            # Re-evaluate detection at this threshold from per_epoch_tau
            detected = []
            per_epoch = r.get("per_epoch_tau", {})
            for epoch_str, tau_val in per_epoch.items():
                if tau_val < tau_threshold:
                    detected.append(int(epoch_str))
        else:
            detected = r.get("detected_epochs_psi", [])

        is_tp, is_fp, is_fn = evaluate_run(
            r["has_drift"], r["injection_epoch"], detected, tau_threshold
        )
        if is_tp:
            tp += 1
        elif is_fp:
            fp += 1
        elif is_fn:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    return {
        "threshold": tau_threshold,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def compute_metrics_by_group(
    results: List[Dict], tau_threshold: float, group_key: str
) -> pd.DataFrame:
    """Compute metrics broken down by group_key (architecture or injection_type)."""
    raw_groups = set(r.get(group_key) for r in results)
    groups = sorted(str(g) if g is not None else "none" for g in raw_groups)
    rows = []
    for g in groups:
        subset = [r for r in results if (str(r.get(group_key)) if r.get(group_key) is not None else "none") == g]
        m = compute_metrics(subset, tau_threshold, key="tau")
        m[group_key] = g
        rows.append(m)
    return pd.DataFrame(rows)


def run_threshold_sweep(
    results: List[Dict],
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
    """Run full threshold sweep and compute per-seed statistics."""
    tau_rows = []
    psi_rows = []

    # Compute PSI metrics once (fixed threshold)
    psi_metrics = compute_metrics(results, PSI_THRESHOLD, key="psi")

    for thresh in TAU_THRESHOLDS:
        m = compute_metrics(results, thresh, key="tau")
        tau_rows.append(m)

    df_tau = pd.DataFrame(tau_rows)
    df_psi = pd.DataFrame([psi_metrics])

    # Per-seed breakdown for best threshold
    best_thresh = tau_rows[np.argmax([r["f1"] for r in tau_rows])]["threshold"]
    seed_results = {}
    for seed in sorted(set(r["seed"] for r in results)):
        subset = [r for r in results if r["seed"] == seed]
        seed_results[str(seed)] = compute_metrics(subset, best_thresh, key="tau")

    per_seed_df = pd.DataFrame(seed_results).T
    per_seed_df.index.name = "seed"

    return df_tau, df_psi, {"best_threshold": best_thresh, "per_seed": seed_results}


def wilcoxon_comparison(results: List[Dict], best_tau_thresh: float) -> Dict:
    """Paired Wilcoxon signed-rank test: Kendall-tau F1 vs PSI and FairCanary F1 per run."""
    tau_f1_scores = []
    psi_f1_scores = []
    fc_f1_scores = []

    for r in results:
        per_epoch = r.get("per_epoch_tau", {})
        detected_tau = [
            int(ep) for ep, tv in per_epoch.items() if tv < best_tau_thresh
        ]
        detected_psi = r.get("detected_epochs_psi", [])
        detected_fc = r.get("detected_epochs_faircanary", [])

        def run_f1(true_drift, inj_ep, detected):
            tp = fp = fn = 0
            if true_drift and inj_ep is not None:
                if any(abs(d - inj_ep) <= 1 for d in detected):
                    tp = 1
                elif len(detected) > 0:
                    fp = 1
                else:
                    fn = 1
            elif len(detected) > 0:
                fp = 1
            p = tp / (tp + fp) if (tp + fp) > 0 else 1.0 if tp > 0 else 0.0
            r_ = tp / (tp + fn) if (tp + fn) > 0 else 1.0 if tp > 0 else 0.0
            return 2 * p * r_ / (p + r_) if (p + r_) > 0 else 0.0

        tau_f1 = run_f1(r["has_drift"], r["injection_epoch"], detected_tau)
        psi_f1 = run_f1(r["has_drift"], r["injection_epoch"], detected_psi)
        fc_f1 = run_f1(r["has_drift"], r["injection_epoch"], detected_fc)
        
        tau_f1_scores.append(tau_f1)
        psi_f1_scores.append(psi_f1)
        fc_f1_scores.append(fc_f1)

    tau_f1_scores = np.array(tau_f1_scores)
    psi_f1_scores = np.array(psi_f1_scores)
    fc_f1_scores = np.array(fc_f1_scores)
    
    diff_psi = tau_f1_scores - psi_f1_scores
    diff_fc = tau_f1_scores - fc_f1_scores

    mean_tau_f1 = float(np.mean(tau_f1_scores))
    mean_psi_f1 = float(np.mean(psi_f1_scores))
    mean_fc_f1 = float(np.mean(fc_f1_scores))
    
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

    # Determine verdict
    if (p_value_psi < 0.05 and mean_tau_f1 > mean_psi_f1) and (p_value_fc < 0.05 and mean_tau_f1 > mean_fc_f1):
        verdict = "Kendall-tau significantly outperforms both PSI and FairCanary"
    elif p_value_psi >= 0.05 and p_value_fc >= 0.05:
        verdict = "Kendall-tau is statistically indistinguishable from both baselines"
    elif p_value_psi < 0.05 and mean_psi_f1 > mean_tau_f1:
        verdict = "PSI significantly outperforms Kendall-tau"
    else:
        verdict = "Mixed results (see p-values)"

    return {
        "n_runs": len(tau_f1_scores),
        "mean_tau_f1": round(mean_tau_f1, 4),
        "mean_psi_f1": round(mean_psi_f1, 4),
        "mean_fc_f1": round(mean_fc_f1, 4),
        "wilcoxon_psi_p_value": round(float(p_value_psi), 6),
        "wilcoxon_fc_p_value": round(float(p_value_fc), 6),
        "verdict": verdict,
    }


def main():
    results, config = load_raw_results()
    print(f"Loaded {len(results)} results from {config.get('n_total', '?')} total")

    # Step 3: Threshold sweep
    df_tau, df_psi, sweep_info = run_threshold_sweep(results)
    best_thresh = sweep_info["best_threshold"]
    per_seed = sweep_info["per_seed"]

    print(f"\nBest Kendall-tau threshold: {best_thresh}")
    print(f"  Precision: {df_tau[df_tau.threshold == best_thresh]['precision'].values[0]:.4f}")
    print(f"  Recall:    {df_tau[df_tau.threshold == best_thresh]['recall'].values[0]:.4f}")
    print(f"  F1:        {df_tau[df_tau.threshold == best_thresh]['f1'].values[0]:.4f}")

    print(f"\nPSI baseline:")
    print(f"  Precision: {df_psi['precision'].values[0]:.4f}")
    print(f"  Recall:    {df_psi['recall'].values[0]:.4f}")
    print(f"  F1:        {df_psi['f1'].values[0]:.4f}")

    # Step 4: Wilcoxon comparison
    wilcoxon_result = wilcoxon_comparison(results, best_thresh)
    print(f"\nWilcoxon comparison:")
    print(f"  Mean tau F1: {wilcoxon_result['mean_tau_f1']:.4f}")
    print(f"  Mean PSI F1: {wilcoxon_result['mean_psi_f1']:.4f}")
    print(f"  Mean FairCanary F1: {wilcoxon_result['mean_fc_f1']:.4f}")
    print(f"  p-value (tau vs PSI): {wilcoxon_result['wilcoxon_psi_p_value']:.6f}")
    print(f"  p-value (tau vs FC):  {wilcoxon_result['wilcoxon_fc_p_value']:.6f}")
    print(f"  Verdict:     {wilcoxon_result['verdict']}")

    # Per-seed summary
    per_seed_df = pd.DataFrame(per_seed).T
    print(f"\nPer-seed F1 at threshold {best_thresh}:")
    print(f"  Mean ± Std: {per_seed_df['f1'].mean():.4f} ± {per_seed_df['f1'].std():.4f}")

    # Per-architecture breakdown
    df_arch = compute_metrics_by_group(results, best_thresh, "architecture")
    print(f"\nPer-architecture at threshold {best_thresh}:")
    print(df_arch[["architecture", "precision", "recall", "f1", "tp", "fp", "fn"]])

    # Per-injection-type breakdown
    df_inj = compute_metrics_by_group(results, best_thresh, "injection_type")
    print(f"\nPer-injection-type at threshold {best_thresh}:")
    print(df_inj[["injection_type", "precision", "recall", "f1", "tp", "fp", "fn"]])

    # Per-injection-epoch breakdown
    df_epoch = compute_metrics_by_group(results, best_thresh, "injection_epoch")
    print(f"\nPer-injection-epoch at threshold {best_thresh}:")
    print(df_epoch[["injection_epoch", "precision", "recall", "f1", "tp", "fp", "fn"]])

    # Build per-run evaluation CSV
    eval_rows = []
    for r in results:
        per_epoch = r.get("per_epoch_tau", {})
        detected_tau_at_best = [
            int(ep) for ep, tv in per_epoch.items() if tv < best_thresh
        ]
        is_tp_tau, is_fp_tau, is_fn_tau = evaluate_run(
            r["has_drift"], r["injection_epoch"], detected_tau_at_best, best_thresh
        )
        is_tp_psi, is_fp_psi, is_fn_psi = evaluate_run(
            r["has_drift"], r["injection_epoch"], r.get("detected_epochs_psi", []), PSI_THRESHOLD
        )

        eval_rows.append(
            {
                "benchmark_id": r["benchmark_id"],
                "architecture": r["architecture"],
                "seed": r["seed"],
                "has_drift": r["has_drift"],
                "injection_epoch": r["injection_epoch"],
                "injection_type": r.get("injection_type", "none"),
                "detected_epochs_tau": detected_tau_at_best,
                "detected_epochs_psi": r.get("detected_epochs_psi", []),
                "tau_tp": int(is_tp_tau),
                "tau_fp": int(is_fp_tau),
                "tau_fn": int(is_fn_tau),
                "psi_tp": int(is_tp_psi),
                "psi_fp": int(is_fp_psi),
                "psi_fn": int(is_fn_psi),
            }
        )

    df_eval = pd.DataFrame(eval_rows)
    csv_path = OUTPUT_DIR / "drift_detection_evaluation.csv"
    df_eval.to_csv(csv_path, index=False)
    print(f"\nPer-run evaluation saved to {csv_path}")

    # Save aggregated metrics
    summary = {
        "config": config,
        "best_tau_threshold": best_thresh,
        "psi_threshold": PSI_THRESHOLD,
        "tau_threshold_sweep": df_tau.to_dict("records"),
        "psi_metrics": df_psi.to_dict("records"),
        "per_seed_f1_at_best": per_seed_df["f1"].to_dict(),
        "per_architecture": df_arch.to_dict("records"),
        "per_injection_type": df_inj.to_dict("records"),
        "per_injection_epoch": df_epoch.to_dict("records"),
        "wilcoxon": wilcoxon_result,
    }
    summary_path = OUTPUT_DIR / "drift_detection_summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"Aggregated summary saved to {summary_path}")

    # Generate threshold ablation table
    print(f"\n{'=' * 80}")
    print("THRESHOLD ABLATION TABLE")
    print(f"{'=' * 80}")
    print(f"{'Threshold':>10} {'Precision':>10} {'Recall':>10} {'F1':>10} {'TP':>5} {'FP':>5} {'FN':>5} {'TN':>5}")
    print("-" * 80)
    for _, row in df_tau.iterrows():
        print(
            f"{row['threshold']:>10.2f} {row['precision']:>10.4f} {row['recall']:>10.4f} "
            f"{row['f1']:>10.4f} {int(row['tp']):>5} {int(row['fp']):>5} {int(row['fn']):>5} {int(row['tn']):>5}"
        )
    print("-" * 80)
    print(f"{'PSI':>10} {df_psi['precision'].values[0]:>10.4f} {df_psi['recall'].values[0]:>10.4f} {df_psi['f1'].values[0]:>10.4f}")

    # Plot Precision, Recall, F1 vs Threshold
    plt.figure(figsize=(8, 6))
    plt.plot(df_tau['threshold'], df_tau['precision'], marker='o', label='Precision')
    plt.plot(df_tau['threshold'], df_tau['recall'], marker='s', label='Recall')
    plt.plot(df_tau['threshold'], df_tau['f1'], marker='^', label='F1 Score')
    plt.axvline(x=best_thresh, color='r', linestyle='--', label=f'Best Threshold ({best_thresh})')
    plt.title('Precision, Recall, and F1 vs. Kendall-Tau Threshold')
    plt.xlabel('Kendall-Tau Threshold')
    plt.ylabel('Score')
    plt.legend()
    plt.grid(True)
    plot_path = OUTPUT_DIR / "threshold_ablation.png"
    plt.savefig(plot_path)
    plt.close()
    print(f"Threshold ablation plot saved to {plot_path}")

    return summary


if __name__ == "__main__":
    main()
