# Trustara AI: Synthetic Drift Detection Benchmark

This repository contains the standalone synthetic benchmark used to evaluate temporal drift detection methods (Kendall-$\tau$, Population Stability Index, and FairCanary-style prediction divergence) on neural networks during training.

## Overview
Existing explanation tools (SHAP, LIME) are static and post-hoc. They cannot reveal *when* or *why* a model's internal logic shifted during training. To evaluate dynamic explainability, we need controlled datasets with ground-truth logical shifts.

This benchmark implements a chronological streaming protocol with 15 synthetic datasets (10 with injected drift, 5 negative controls). By chunking the datasets and training sequential epochs, we perfectly simulate an online learning environment.

### The Problem with Rank-Based Approaches
This benchmark helps characterize exactly where rank-based approaches (like Kendall-$\tau$) fail: they miss gradual magnitude drifts where the relative feature ranking remains intact but the magnitude of attributions diverges. Population Stability Index (PSI) acts as a robust baseline that successfully catches these magnitude shifts.

## Files
- `synthetic_drift_benchmark.py`: Generates the 15 datasets (chunked temporally) with precise injection of drift or pure noise.
- `pytorch_architectures.py`: Contains the PyTorch models used for the evaluation.
- `run_drift_detection.py`: Runs the benchmark on all 225 combinations (datasets $\times$ architectures $\times$ seeds), tuning the thresholds on a split and testing on the held-out set.
- `evaluate_drift_detection.py`: Analyzes the output of the benchmark and generates Precision/Recall/F1 metrics.
- `temporal_explainer.py`: The core Trustara component that tracks epoch-wise SHAP trajectories and computes Kendall-$\tau$ and PSI.

## Usage
1. Generate the data: `python synthetic_drift_benchmark.py`
2. Run the detection benchmark: `python run_drift_detection.py`
3. Evaluate the results: `python evaluate_drift_detection.py`

## Dependencies
- `torch`
- `shap`
- `pandas`
- `numpy`
- `scikit-learn`
- `scipy`
