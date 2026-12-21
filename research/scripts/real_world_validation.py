import sys
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.datasets import fetch_openml

# Add backend/src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "src"))

from core.temporal_explainer import TemporalExplainer
from core.drift_baselines import calculate_multivariate_psi

warnings.filterwarnings("ignore")
SEED = 42

def main():
    print("Fetching real-world dataset: Electricity Pricing (ELEC2)...")
    # The Electricity dataset is a widely used benchmark for concept drift
    # It tracks electricity prices in New South Wales (NSW), Australia.
    # Prices change dynamically based on supply/demand.
    data = fetch_openml(name='electricity', version=1, as_frame=True, parser='auto')
    
    df = data.frame
    
    # Preprocess
    # Drop categorical columns for simplicity in this baseline, keep numeric
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    
    X_all = df[numeric_cols].values
    
    # Target is binary: 'UP' or 'DOWN'
    y_str = df['class'].values
    y_all = (y_str == 'UP').astype(int)
    
    n_samples = len(X_all)
    print(f"Loaded {n_samples} samples with {len(numeric_cols)} features.")
    
    # We simulate time passing by dividing the dataset into 10 chronological chunks
    N_EPOCHS = 10
    CHUNK_SIZE = n_samples // N_EPOCHS
    
    explainer = TemporalExplainer()
    psi_scores = []
    
    print("\nSimulating chronological model training (Real-World Case Study)...")
    for epoch in range(1, N_EPOCHS + 1):
        end_idx = epoch * CHUNK_SIZE
        X_cum = X_all[:end_idx]
        y_cum = y_all[:end_idx]
        
        # Calculate PSI
        if epoch > 1:
            start_curr = (epoch - 1) * CHUNK_SIZE
            X_curr = X_all[start_curr:end_idx]
            X_prev = X_all[start_curr - CHUNK_SIZE:start_curr]
            
            df_curr = pd.DataFrame(X_curr, columns=numeric_cols)
            df_prev = pd.DataFrame(X_prev, columns=numeric_cols)
            psi = calculate_multivariate_psi(df_prev, df_curr, buckets=10)
            psi_scores.append(psi)
        else:
            psi_scores.append(0.0)
            
        scaler = StandardScaler()
        X_cum_s = scaler.fit_transform(X_cum)
        
        clf = LogisticRegression(max_iter=500, random_state=SEED)
        clf.fit(X_cum_s, y_cum)
        
        # Sample
        X_sample = pd.DataFrame(X_cum_s, columns=numeric_cols).sample(n=min(100, len(X_cum_s)), random_state=SEED)
        
        # Track SHAP
        explainer.track_epoch(clf, X_sample, epoch, explainer_type='linear')
        
        print(f"Chunk {epoch}: trained on {len(X_cum)} samples. Max PSI={psi_scores[-1]:.3f}")

    print("\n--- CRITICAL MOMENTS DETECTED BY TEMPORAL EXPLAINER ---")
    if not explainer.critical_moments:
        print("No critical moments detected (tau threshold not crossed).")
    for m in explainer.critical_moments:
        print(f"Epoch {m['epoch']}: {m['description']}")
        
    print("\n--- PSI DRIFT ALARMS (>0.2) ---")
    psi_alarms = [i + 1 for i, p in enumerate(psi_scores) if p > 0.2]
    print(f"Epochs with PSI > 0.2: {psi_alarms if psi_alarms else 'None'}")
    
    # Save the output
    out_dir = Path(__file__).resolve().parent.parent / "results"
    out_dir.mkdir(exist_ok=True)
    
    with open(out_dir / "real_world_validation.txt", "w") as f:
        f.write("Real-World Validation: Electricity Pricing (ELEC2)\n")
        f.write("Temporal Explainer detected critical moments:\n")
        for m in explainer.critical_moments:
            f.write(f"Epoch {m['epoch']}: {m['description']}\n")
        f.write(f"PSI alarms: {psi_alarms}\n")

if __name__ == "__main__":
    main()
