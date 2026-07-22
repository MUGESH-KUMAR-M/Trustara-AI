import json
import numpy as np
from scipy.stats import wilcoxon
import sys
import os

sys.path.append('synthetic_benchmark_release')
from evaluate_drift_detection import load_raw_results, evaluate_run, compute_fpr, compute_metrics, HELDOUT_SET

results, _ = load_raw_results()
held_results = [r for r in results if r['benchmark_id'] in HELDOUT_SET]

tau_thresh = 0.90
psi_thresh = 0.01

def get_ensemble_detected(r):
    detected_tau = [int(ep) for ep, tv in r.get('per_epoch_tau', {}).items() if tv < tau_thresh]
    detected_psi = [i + 2 for i, psi_val in enumerate(r.get('psi_trajectory', [])) if psi_val > psi_thresh]
    return list(set(detected_tau + detected_psi))

# Compute metrics
def custom_compute_metrics(results, get_detected_fn):
    tp, fp, fn, tn = 0, 0, 0, 0
    for r in results:
        detected = get_detected_fn(r)
        is_tp, is_fp, is_fn = evaluate_run(r['has_drift'], r['injection_epoch'], detected)
        if is_tp: tp += 1
        elif is_fp: fp += 1
        elif is_fn: fn += 1
        else: tn += 1
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    
    return {'precision': precision, 'recall': recall, 'f1': f1, 'fpr': fpr}

eval_tau = compute_metrics(held_results, tau_thresh, 'tau')
eval_psi = compute_metrics(held_results, psi_thresh, 'psi')

eval_ens = custom_compute_metrics(held_results, get_ensemble_detected)

neg_controls = [r for r in held_results if not r['has_drift']]
fp_ens = 0
for r in neg_controls:
    if len(get_ensemble_detected(r)) > 0:
        fp_ens += 1
fpr_neg_ens = fp_ens / len(neg_controls) if neg_controls else 0.0

print(f"Tau F1: {eval_tau['f1']:.3f}")
print(f"PSI F1: {eval_psi['f1']:.3f}")
print(f"Ensemble Precision: {eval_ens['precision']:.3f}")
print(f"Ensemble Recall: {eval_ens['recall']:.3f}")
print(f"Ensemble F1: {eval_ens['f1']:.3f}")
print(f"Ensemble FPR (Negative Controls): {fpr_neg_ens:.3f}")

# Wilcoxon
def run_f1(r, get_det):
    det = get_det(r)
    is_tp, is_fp, is_fn = evaluate_run(r['has_drift'], r['injection_epoch'], det)
    tp, fp, fn = int(is_tp), int(is_fp), int(is_fn)
    p = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if tp > 0 else 0.0)
    rec = tp / (tp + fn) if (tp + fn) > 0 else (1.0 if tp > 0 else 0.0)
    return 2 * p * rec / (p + rec) if (p + rec) > 0 else 0.0

f1_psi = [run_f1(r, lambda x: [i + 2 for i, psi_val in enumerate(x.get('psi_trajectory', [])) if psi_val > psi_thresh]) for r in held_results]
f1_ens = [run_f1(r, get_ensemble_detected) for r in held_results]

diff = np.array(f1_ens) - np.array(f1_psi)
nonzero_mask = np.abs(diff) > 1e-10

if nonzero_mask.sum() >= 5:
    res = wilcoxon(diff[nonzero_mask])
elif nonzero_mask.sum() > 0:
    res = wilcoxon(diff[nonzero_mask], method='exact')
else:
    res = (0.0, 1.0)

print(f"\nRaw WilcoxonResult object: {res}")
stat, p_value = res if isinstance(res, tuple) else (res.statistic, res.pvalue)
print(f"Wilcoxon Ensemble vs PSI (which was better): p={p_value:.4f}")
