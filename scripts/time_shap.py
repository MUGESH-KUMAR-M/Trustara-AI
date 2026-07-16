"""Profile SHAP GradientExplainer time."""
import time
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pytorch_architectures import SimpleMLP

np.random.seed(42)
torch.manual_seed(42)

device = "cuda"

model = SimpleMLP(input_dim=15).to(device)

X_bg = torch.randn(100, 15).to(device)
X_val = torch.randn(100, 15).to(device)

import shap

# Warmup
print("Warmup...")
t0 = time.time()
explainer = shap.GradientExplainer(model, X_bg)
sv = explainer.shap_values(X_val)
print(f"First call: {time.time()-t0:.1f}s")

# Timed
t0 = time.time()
for _ in range(3):
    explainer = shap.GradientExplainer(model, X_bg)
    sv = explainer.shap_values(X_val)
print(f"Avg: {(time.time()-t0)/3:.1f}s per call")
print(f"SHAP values shape: {np.array(sv).shape}")
