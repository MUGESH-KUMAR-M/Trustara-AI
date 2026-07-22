import pandas as pd
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'backend'))
from src.preprocessing.fair_feature_engineer import FairFeatureEngineer

datasets = ['drift_004', 'drift_008', 'control_001']

for ds in datasets:
    print(f"--- Diagnosing {ds} ---")
    df = pd.read_parquet(f'data/synthetic_drift/{ds}/data.parquet')
    
    print(f"Total samples: {len(df)}")
    
    sensitive_counts = df['feature_0'].value_counts().to_dict()
    print(f"Sensitive subgroup counts: {sensitive_counts}")
    
    ffe = FairFeatureEngineer()
    res = ffe.select_fair_features(df, target='target', sensitive_attribute='feature_0')
    
    selected = res['selected_features']
    rejected = res['rejected_features']
    
    print(f"Original features: {len(selected) + len(rejected)}")
    print(f"Selected features: {len(selected)}")
    print(f"Rejected features: {len(rejected)}")
    if len(rejected) > 0:
        print(f"Example rejections: {[r['feature'] for r in rejected[:3]]}")
    print()
