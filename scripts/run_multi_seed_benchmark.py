"""
Run benchmarks across multiple seeds to assess statistical stability
Tests key metrics (DI_passive, DI_active) across 5 different seeds
"""
import os
import sys
import numpy as np
import random
import pandas as pd

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from src.utils.benchmark_datasets import load_dataset
from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from src.core.explainable_model_builder import ExplainableModelBuilder
from src.core.data_health_checker import DataHealthChecker

SEEDS = [42, 123, 456, 789, 999]

def evaluate_single_seed(dataset_name: str, seed: int):
    """Evaluate a single dataset with a specific seed"""
    # Set seed
    random.seed(seed)
    np.random.seed(seed)
    
    try:
        df, target, sensitive = load_dataset(dataset_name)
        
        # Data Health Check
        dhc = DataHealthChecker()
        df_clean = dhc.auto_clean(df)
        
        # Fairness evaluation
        ffe = FairFeatureEngineer()
        X = df_clean.drop(columns=[target])
        y = df_clean[target]
        
        # Train-test split
        from sklearn.model_selection import train_test_split
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=seed,
            stratify=y if y.nunique() < 20 else None
        )
        
        # Build model
        emb = ExplainableModelBuilder()
        result = emb.auto_build(X_train, y_train)
        
        # Calculate DI before
        base_clf = result['model']
        preds_base = base_clf.predict(emb.transform(X_test))
        groups = X_test[sensitive].unique()
        pr_base = {g: preds_base[X_test[sensitive] == g].mean() for g in groups}
        di_before = min(pr_base.values()) / max(pr_base.values()) if max(pr_base.values()) > 0 else 0
        
        # Passive mitigation
        fair_result = ffe.select_fair_features(df_clean, target, sensitive)
        kept_features = fair_result['selected_features']
        X_train_fair = X_train[kept_features]
        X_test_fair = X_test[kept_features]
        
        emb_fair = ExplainableModelBuilder()
        result_fair = emb_fair.auto_build(X_train_fair, y_train)
        preds_passive = result_fair['model'].predict(emb_fair.transform(X_test_fair))
        pr_passive = {g: preds_passive[X_test[sensitive] == g].mean() for g in groups}
        di_passive = min(pr_passive.values()) / max(pr_passive.values()) if max(pr_passive.values()) > 0 else 0
        
        return {
            'seed': seed,
            'di_before': di_before,
            'di_passive': di_passive,
            'accuracy': result['performance']['accuracy'] if 'accuracy' in result['performance'] else result['performance'].get('r2', 0)
        }
    except Exception as e:
        print(f"Error with seed {seed}: {e}")
        return None

def run_multi_seed_analysis():
    """Run analysis across all seeds for key datasets"""
    datasets = ['adult', 'compas', 'german', 'framingham']  # Key classification datasets
    all_results = []
    
    for ds in datasets:
        print(f"\n{'='*50}")
        print(f"Dataset: {ds}")
        print(f"{'='*50}")
        
        seed_results = []
        for seed in SEEDS:
            print(f"  Running with seed {seed}...")
            res = evaluate_single_seed(ds, seed)
            if res:
                res['dataset'] = ds
                seed_results.append(res)
        
        if seed_results:
            # Calculate statistics
            df_seeds = pd.DataFrame(seed_results)
            
            for seed_res in seed_results:
                all_results.append(seed_res)
            
            print(f"\n  Results for {ds}:")
            print(f"    DI_before: {df_seeds['di_before'].mean():.4f} ± {df_seeds['di_before'].std():.4f}")
            print(f"    DI_passive: {df_seeds['di_passive'].mean():.4f} ± {df_seeds['di_passive'].std():.4f}")
            print(f"    Accuracy: {df_seeds['accuracy'].mean():.4f} ± {df_seeds['accuracy'].std():.4f}")
    
    # Save detailed results
    df_all = pd.DataFrame(all_results)
    df_all.to_csv(os.path.join(os.path.dirname(__file__), '..', 'results', 'multi_seed_benchmark.csv'), index=False)
    
    # Generate summary statistics
    summary = df_all.groupby('dataset').agg({
        'di_before': ['mean', 'std'],
        'di_passive': ['mean', 'std'],
        'accuracy': ['mean', 'std']
    }).round(4)
    
    summary.to_csv(os.path.join(os.path.dirname(__file__), '..', 'results', 'multi_seed_summary.csv'))
    
    print(f"\n{'='*50}")
    print("MULTI-SEED SUMMARY")
    print(f"{'='*50}")
    print(summary)
    
    return df_all, summary

if __name__ == "__main__":
    df_all, summary = run_multi_seed_analysis()
    print("\nResults saved to results/multi_seed_benchmark.csv and results/multi_seed_summary.csv")
