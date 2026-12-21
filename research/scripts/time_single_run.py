"""Time a single run to estimate total time for 225 runs."""
import json
import time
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
feature_cols = [c for c in df.columns if c != "target"]
X = df[feature_cols].values.astype(np.float32)
y = df["target"].values.astype(np.float32)

scaler = StandardScaler()
X = scaler.fit_transform(X)

split = int(len(X) * 0.8)
X_train, X_test = X[:split], X[split:]
y_train, y_test = y[:split], y[split:]
X_val = X_test[:100]

model = SimpleMLP(input_dim=15).to("cuda")
criterion = torch.nn.BCEWithLogitsLoss()
optimizer = torch.optim.Adam(model.parameters(), lr=0.001)

explainer = TemporalExplainer()
callback = TrustaraPyTorchCallback(explainer=explainer, X_val=X_val, val_batch_size=100, device="cuda")

t0 = time.time()
model.train()
for epoch in range(10):
    perm = np.random.permutation(len(X_train))
    Xs = X_train[perm]
    ys = y_train[perm]
    for start in range(0, len(Xs), 256):
        end = min(start + 256, len(Xs))
        Xb = torch.FloatTensor(Xs[start:end]).to("cuda")
        yb = torch.FloatTensor(ys[start:end]).to("cuda").unsqueeze(1)
        optimizer.zero_grad()
        loss = criterion(model(Xb), yb)
        loss.backward()
        optimizer.step()
    callback.on_epoch_end(model, epoch)

elapsed = time.time() - t0
print(f"10 epochs completed in {elapsed:.1f}s ({elapsed/10:.2f}s/epoch)")
print(f"Estimated for 225 runs: {elapsed * 225 / 60:.0f} minutes")
