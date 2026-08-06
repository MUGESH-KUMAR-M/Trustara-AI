import os
import sys
import pandas as pd
import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from src.utils.benchmark_datasets import load_dataset
from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from src.core.explainable_model_builder import ExplainableModelBuilder
from sklearn.model_selection import KFold
import warnings
warnings.filterwarnings('ignore')

def run_ablation():
    print("Running Ablation Study on Adult Dataset...")
    df, target, sensitive = load_dataset('adult')
    
    # 1. Analyze features for bias
    ffe = FairFeatureEngineer()
    feature_cols = [c for c in df.columns if c not in [target, sensitive]]
    
    for feature in feature_cols:
        ffe.analyze_feature_fairness(df, feature, target, sensitive)
        
    # Sort features by bias amplification (descending)
    sorted_features = sorted(
        ffe.feature_scores.items(),
        key=lambda x: x[1].get('bias_amplification', 0),
        reverse=True
    )
    
    ranked_features = [f[0] for f in sorted_features]
    
    # Set up 5-fold CV to get robust estimates
    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    
    results = []
    
    # We will test dropping 0 to 5 features (or up to half)
    max_drop = min(10, len(ranked_features))
    
    for n_drop in range(0, max_drop + 1):
        if n_drop == 0:
            kept_features = ranked_features + [sensitive]
            dropped_list = "None"
        else:
            kept_features = ranked_features[n_drop:] + [sensitive]
            dropped_list = ", ".join(ranked_features[:n_drop])
            
        print(f"\nEvaluating with {n_drop} features dropped: {dropped_list}")
        
        fold_f1s = []
        fold_dis = []
        
        X = df[kept_features]
        y = df[target]
        groups = df[sensitive]
        
        for fold, (train_idx, test_idx) in enumerate(kf.split(X)):
            X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
            y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
            
            emb = ExplainableModelBuilder()
            res = emb.auto_build(X_train, y_train, test_size=0.1, model_preference='LightGBM')
            model = res['model']
            
            X_test_transformed = pd.DataFrame(emb.transform(X_test), columns=X_test.columns)
            preds = model.predict(X_test_transformed)
            
            from sklearn.metrics import f1_score
            y_test_encoded = emb.transform_target(y_test)
            f1 = f1_score(y_test_encoded, preds, average='weighted', zero_division=0)
            
            unique_groups = groups.iloc[test_idx].unique()
            pr = {g: preds[groups.iloc[test_idx] == g].mean() for g in unique_groups}
            if len(pr) > 0 and max(pr.values()) > 0:
                di = min(pr.values()) / max(pr.values())
            else:
                di = 0.0
                
            fold_f1s.append(f1)
            fold_dis.append(di)
            
        mean_f1 = np.mean(fold_f1s)
        mean_di = np.mean(fold_dis)
        
        results.append({
            'Features Dropped': n_drop,
            'Dropped Names': dropped_list,
            'F1 Score (Mean)': round(mean_f1, 4),
            'DI (Mean)': round(mean_di, 4),
            'F1 Std': round(np.std(fold_f1s), 4),
            'DI Std': round(np.std(fold_dis), 4)
        })
        
        print(f"  Result -> F1: {mean_f1:.4f}, DI: {mean_di:.4f}")
        
    df_res = pd.DataFrame(results)
    
    out_dir = os.path.join(os.path.dirname(__file__), '..', 'results')
    os.makedirs(out_dir, exist_ok=True)
    df_res.to_csv(os.path.join(out_dir, 'ablation_study_adult.csv'), index=False)
    
    print("\n\n=== ABLATION STUDY SUMMARY ===")
    print(df_res.to_string(index=False))
    print(f"\nResults saved to results/ablation_study_adult.csv")

if __name__ == "__main__":
    run_ablation()
