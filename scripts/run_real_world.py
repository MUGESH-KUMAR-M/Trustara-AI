"""
Run the Trustara drift detection pipeline on real-world datasets.
Simulates a model trained sequentially over 5 chronological checkpoints (epochs).
"""

import os
import sys
import json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from src.core.callbacks import TrustaraPyTorchCallback
from src.core.temporal_explainer import TemporalExplainer
from src.core.drift_baselines import calculate_psi
from scipy.stats import kendalltau

def compute_tau_trajectory(shap_history: list) -> list:
    taus = []
    for i in range(1, len(shap_history)):
        prev = shap_history[i - 1]["feature_importance"]
        curr = shap_history[i]["feature_importance"]
        all_features = list(set(prev.keys()) | set(curr.keys()))
        prev_vals = [prev.get(f, 0.0) for f in all_features]
        curr_vals = [curr.get(f, 0.0) for f in all_features]
        tau, _ = kendalltau(prev_vals, curr_vals)
        if np.isnan(tau): tau = 1.0
        taus.append(tau)
    return taus

DATA_DIR = ROOT / "data" / "real_world"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Fixed seed for reproducibility
SEED = 42
torch.manual_seed(SEED)
np.random.seed(SEED)

class SimpleMLP(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
    def forward(self, x):
        return self.net(x)

def load_checkpoint(dataset_name: str, cp_num: int):
    path = DATA_DIR / dataset_name / f"checkpoint_{cp_num}.csv"
    if not path.exists():
        return None
    return pd.read_csv(path)

def run_real_world_pipeline(dataset_name: str):
    print(f"\n==============================================")
    print(f"Running Real-World Pipeline on: {dataset_name}")
    print(f"==============================================")
    
    # Load checkpoint 1 to define input dimension and validation set
    cp1 = load_checkpoint(dataset_name, 1)
    if cp1 is None:
        print(f"Error: No data found for {dataset_name}.")
        return None
        
    X_val_df = cp1.drop(columns=["target"]).sample(frac=0.2, random_state=SEED)
    y_val_df = cp1.loc[X_val_df.index, "target"]
    
    # Cast everything to float, handling NaNs
    X_val_df = X_val_df.apply(pd.to_numeric, errors='coerce').fillna(0).astype(np.float32)
    y_val_df = pd.to_numeric(y_val_df, errors='coerce').fillna(0).astype(np.float32)
    
    # We will use the first feature as the pseudo "sensitive attribute" for FairCanary
    sens_feature_name = X_val_df.columns[0]
    sens_attr_val = (X_val_df[sens_feature_name] > X_val_df[sens_feature_name].median()).astype(int).values
    
    X_val = torch.FloatTensor(X_val_df.values)
    input_dim = X_val.shape[1]
    
    model = SimpleMLP(input_dim)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.BCELoss()
    
    explainer = TemporalExplainer()
    callback = TrustaraPyTorchCallback(explainer, X_val.numpy())
    
    psi_trajectory = []
    fc_divergence = []
    
    for epoch in range(1, 6):
        cp_data = load_checkpoint(dataset_name, epoch)
        if cp_data is None: break
        
        # Remove validation rows from CP1
        if epoch == 1:
            cp_data = cp_data.drop(index=X_val_df.index)
            
        # Cast training data
        X_train_df = cp_data.drop(columns=["target"]).apply(pd.to_numeric, errors='coerce').fillna(0).astype(np.float32)
        y_train_df = pd.to_numeric(cp_data["target"], errors='coerce').fillna(0).astype(np.float32)
        
        X_train = torch.FloatTensor(X_train_df.values)
        y_train = torch.FloatTensor(y_train_df.values).unsqueeze(1)
        
        dataset = TensorDataset(X_train, y_train)
        loader = DataLoader(dataset, batch_size=256, shuffle=True)
        
        model.train()
        for batch_x, batch_y in loader:
            optimizer.zero_grad()
            out = model(batch_x)
            loss = criterion(out, batch_y)
            loss.backward()
            optimizer.step()
            
        # Run Trustara Callback
        callback.on_epoch_end(model, epoch)
        
        # Compute PSI Baseline
        if len(explainer.shap_history) >= 2:
            prev_imp = explainer.shap_history[-2]["feature_importance"]
            curr_imp = explainer.shap_history[-1]["feature_importance"]
            all_features = list(set(prev_imp.keys()) | set(curr_imp.keys()))
            prev_arr = np.array([prev_imp.get(f, 0.0) for f in all_features])
            curr_arr = np.array([curr_imp.get(f, 0.0) for f in all_features])
            psi = calculate_psi(prev_arr, curr_arr, buckets=10)
            psi_trajectory.append(float(psi))
        
        # Compute FairCanary Baseline
        model.eval()
        with torch.no_grad():
            preds = model(X_val).squeeze().numpy()
        
        group_0_preds = preds[sens_attr_val == 0]
        group_1_preds = preds[sens_attr_val == 1]
        
        div = 0.0
        if len(group_0_preds) > 0 and len(group_1_preds) > 0:
            div = float(np.abs(group_0_preds.mean() - group_1_preds.mean()))
        fc_divergence.append(div)
        
        print(f"Checkpoint {epoch} complete.")
        
    # Analyze detected drifts
    tau_trajectory = compute_tau_trajectory(explainer.shap_history)
    detected_tau = [i + 2 for i, tau in enumerate(tau_trajectory) if tau < 0.90]
    detected_psi = [i + 2 for i, psi in enumerate(psi_trajectory) if psi > 0.01]
    
    # FairCanary peak detection
    detected_fc = []
    if len(fc_divergence) >= 2:
        diffs = np.abs(np.diff(fc_divergence))
        mean_diff = np.mean(diffs)
        std_diff = np.std(diffs)
        for i, diff in enumerate(diffs):
            if diff > mean_diff + 2 * std_diff:
                detected_fc.append(i + 2)
                
    result = {
        "dataset": dataset_name,
        "tau_trajectory": tau_trajectory,
        "psi_trajectory": psi_trajectory,
        "fc_divergence": fc_divergence,
        "detected_tau": detected_tau,
        "detected_psi": detected_psi,
        "detected_fc": detected_fc
    }
    
    print("\n--- RESULTS ---")
    print(f"Kendall-tau detections (threshold=0.90): {detected_tau}")
    print(f"PSI detections (threshold=0.01): {detected_psi}")
    print(f"FairCanary detections: {detected_fc}")
    
    return result

if __name__ == "__main__":
    res_elec = run_real_world_pipeline("electricity")
    res_air = run_real_world_pipeline("airlines")
    
    with open(RESULTS_DIR / "real_world_results.json", "w") as f:
        json.dump({"electricity": res_elec, "airlines": res_air}, f, indent=2)
        
    print("\nSaved real-world results to results/real_world_results.json")
