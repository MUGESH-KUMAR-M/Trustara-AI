# Reproducing the Trustara AI Results

> Since 2026-12-21 everything in this guide lives under `research/`; run the commands from that folder. The scripts are unchanged: they resolve `ROOT` to `research/` and reach the backend through the `research/backend` link.

To ensure transparency and rigorous evaluation, this guide explains how to reproduce the benchmark results across multiple datasets (Adult Income, German Credit, Framingham Heart Study) and verify the Continuous Trust Score (CTS) sensitivity tests.

## 1. Setup Environment

First, ensure you have Python 3.12+ installed.
Clone the repository and install the strict dependencies:

```bash
git clone <repository_url>
cd Trust-AI/research          # all research code, data and results live here
pip install -r requirements.txt
```

*Note: Key dependencies include `fairlearn` for active bias mitigation, `shap` for explainability tracking, and `scipy` for Kendall Tau rank correlations.*

## 2. World-Class Benchmark Execution

We run a full evaluation pipeline across multiple domains:
- **UCI Adult Income** (Existing benchmark)
- **German Credit** (Finance)
- **Framingham Heart Study** (Healthcare)

To run the pipeline and generate the empirical findings:

```bash
python scripts/run_world_class_benchmarks.py      # run from research/
```

This script will output `results/world_class_benchmarks.csv` containing:
- Data Health Check (out of 100)
- Pre-mitigation Disparate Impact (DI)
- Passive Mitigation (Pareto Feature Suppression) DI
- Active Mitigation (Fairlearn Exponentiated Gradient) DI
- Number of critical moments (SHAP drift detected via Kendall Tau)

### Important Note on Datasets
The script fetches openML datasets dynamically. During testing, the COMPAS dataset (data_id=42192) failed due to schema mismatches, but Adult, German, and Framingham provided robust evidence.

## 3. CTS Weight Sensitivity Analysis

To prove that the Continuous Trust Score (CTS) formulation is robust and not easily "gamed" by picking arbitrary weights, we run an ablation study testing extreme variations of component weights (performance-heavy, fairness-heavy, uniform, etc.).

```bash
python scripts/run_cts_sensitivity.py
```

This will output `results/cts_sensitivity.csv` and log the variance across weight configurations. Our tests show an extremely low variance (e.g., 0.000025), proving the CTS formulation behaves consistently regardless of reasonable subjective weighting.

## 4. Model Training Callbacks (Optional)

If integrating Trustara into your own training loops (PyTorch or Keras), utilize the callbacks provided in `backend/src/core/callbacks.py` (reachable from research/ through the `research/backend` link). These hooks track feature importance (SHAP) evolution epoch-by-epoch.
