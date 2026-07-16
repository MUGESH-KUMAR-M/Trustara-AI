"""Quick test of the full single-run pipeline."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.core.temporal_explainer import TemporalExplainer
from src.core.callbacks import TrustaraPyTorchCallback
from pytorch_architectures import SimpleMLP

np.random.seed(42)
torch.manual_seed(42)

ROOT = Path(__file__).resolve().parent.parent
bench_dir = ROOT / "data" / "synthetic_drift" / "drift_001"
df = pd.read_csv(bench_dir / "data.csv")
with open(bench_dir / "ground_truth.json") as f:
    gt = json.load(f)

print(f"Benchmark: drift_001, has_drift={gt['has_drift']}, injection_epoch={gt['injection_epoch']}")
print(f"Data shape: {df.shape}")

feature_cols = [c for c in df.columns if c != "target"]
X = df[feature_cols].values.astype(np.float32)
y = df["target"].values.astype(np.float32)

scaler = StandardScaler()
X = scaler.fit_transform(X)

split = int(len(X) * 0.8)
X_train, X_test = X[:split], X[split:]
y_train, y_test = y[:split], y[split:]
X_val = X_test[:200]

print(f"Train: {len(X_train)}, Test: {len(X_test)}, Val: {len(X_val)}")

model = SimpleMLP(input_dim=15)
criterion = torch.nn.BCEWithLogitsLoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.001)

explainer = TemporalExplainer()
callback = TrustaraPyTorchCallback(explainer=explainer, X_val=X_val)

model.train()
for epoch in range(5):
    perm = np.random.permutation(len(X_train))
    Xs = X_train[perm]
    ys = y_train[perm]
    for start in range(0, len(Xs), 128):
        end = min(start + 128, len(Xs))
        Xb = torch.FloatTensor(Xs[start:end])
        yb = torch.FloatTensor(ys[start:end]).unsqueeze(1)
        optimizer.zero_grad()
        loss = criterion(model(Xb), yb)
        loss.backward()
        optimizer.step()
    callback.on_epoch_end(model, epoch)

print(f"SHAP history length: {len(explainer.shap_history)}")
print(f"Critical moments: {len(explainer.critical_moments)}")
for m in explainer.critical_moments:
    print(f"  Epoch {m['epoch']}: tau={m['tau']:.3f}")
print("Single run test: PASSED")
