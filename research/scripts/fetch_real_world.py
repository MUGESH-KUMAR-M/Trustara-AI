"""
Fetch and prepare real-world datasets for Step 5.
Uses scikit-learn OpenML fetcher for:
1. Electricity (ID 151)
2. Airlines (ID 1169)
"""

import os
import sys
from pathlib import Path
import pandas as pd
from sklearn.datasets import fetch_openml

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "real_world"
DATA_DIR.mkdir(parents=True, exist_ok=True)

def fetch_and_split(dataset_name: str, openml_id: int, time_col: str = None, target_col: str = None):
    print(f"Fetching {dataset_name} (OpenML ID: {openml_id})...")
    # Using as_frame=True to get a pandas dataframe directly
    data = fetch_openml(data_id=openml_id, as_frame=True, parser='auto')
    
    df = data.frame
    target_name = data.target_names[0] if not target_col else target_col
    
    # If the dataset has a known chronological order but no explicit time column, we assume it's already sorted chronologically (true for Elec and Airlines)
    if time_col and time_col in df.columns:
        df = df.sort_values(by=time_col)
    
    print(f"{dataset_name} loaded: {len(df)} rows.")
    
    # Clean up categoricals for simplicity in our ML models (one-hot encode)
    X = df.drop(columns=[target_name])
    y = df[target_name]
    
    # Basic encoding
    X_num = X.select_dtypes(include=['number'])
    X_cat = X.select_dtypes(exclude=['number'])
    if not X_cat.empty:
        X_cat = pd.get_dummies(X_cat, drop_first=True)
    
    X_clean = pd.concat([X_num, X_cat], axis=1)
    
    # Binarize target
    if y.dtype == 'object' or y.dtype.name == 'category':
        y = (y == y.unique()[0]).astype(int)
        
    final_df = X_clean.copy()
    final_df['target'] = y
    
    # Split into 5 chronological checkpoints
    checkpoint_size = len(final_df) // 5
    
    out_dir = DATA_DIR / dataset_name
    out_dir.mkdir(parents=True, exist_ok=True)
    
    for i in range(5):
        start_idx = i * checkpoint_size
        # Last checkpoint takes the remainder
        end_idx = (i + 1) * checkpoint_size if i < 4 else len(final_df)
        
        chunk = final_df.iloc[start_idx:end_idx]
        chunk_path = out_dir / f"checkpoint_{i+1}.csv"
        chunk.to_csv(chunk_path, index=False)
        print(f"Saved {dataset_name} Checkpoint {i+1}: {len(chunk)} rows.")
        
    print(f"--- {dataset_name} Preparation Complete ---\n")

if __name__ == "__main__":
    # Electricity dataset: known for temporal drift
    fetch_and_split("electricity", 151)
    
    # Airlines dataset: known for concept drift (flight delays)
    fetch_and_split("airlines", 1169)
