# Trust-AI: Evaluation Pipeline and Benchmarks

This repository contains the complete experimental code to reproduce the claims in our paper.

## Prerequisites
- Python 3.10+
- Install dependencies: `pip install -r requirements.txt`

## Running the Benchmarks

### 1. Fairness and Mitigation (Tables VII & VIII)
This pipeline uses an automated ExplainableModelBuilder to select optimal interpretable models and passive/active mitigations.
```bash
# Run multi-seed fairness benchmark on core datasets
python scripts/run_multi_seed_benchmark.py

# Run feature ablation study to observe F1 vs DI tradeoffs
python scripts/run_ablation_study.py
```

### 2. Training-Time Drift Detection (Table VI)
This suite evaluates the `TemporalExplainer` on 225 independent PyTorch runs using 15 temporal streams (10 with injected drift, 5 negative controls).
```bash
# First, generate the synthetic drift datasets
python scripts/synthetic_drift_benchmark.py --generate

# Run the PyTorch neural architectures and collect SHAP trajectories
python scripts/run_drift_detection.py

# Evaluate detection performance and compute Wilcoxon statistical significance
python scripts/evaluate_drift_detection.py
```

## Architectures Used
- **Fairness Benchmark**: Dynamically selects from `LightGBM`, `RandomForest`, `LogisticRegression`, `XGBoost`, and `DecisionTree` depending on the dataset.
- **Drift Benchmark**: Evaluates three distinct PyTorch architectures: `SimpleMLP`, `DeepMLP`, and `TabularResNet`.
