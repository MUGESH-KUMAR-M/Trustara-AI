import os
import sys
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
import random

# We will set SEED dynamically in main()
SEED = 42

# Ensure backend is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from src.utils.benchmark_datasets import load_dataset
from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from src.core.temporal_explainer import TemporalExplainer
from src.core.data_health_checker import DataHealthChecker

import logging
logging.basicConfig(level=logging.INFO, format='%(message)s')

def evaluate_dataset(name: str, skip_active_mitigation: bool = False):
    print(f"\n{'='*50}\nEvaluating Dataset: {name}\n{'='*50}")
    if skip_active_mitigation:
        print("NOTE: Active mitigation skipped for determinism testing")
    try:
        df, target, sensitive = load_dataset(name)
        
        # 1. Data Health Check
        print("\n--- 1. Data Health Check ---")
        dhc = DataHealthChecker()
        health_report = dhc.analyze_full_health(df)
        print(f"Initial Health Score: {health_report['overall_score']:.1f}/100")
        
        df_clean = dhc.auto_clean(df)
        print(f"Rows after remediation: {len(df_clean)} (from {len(df)})")
        
        # 2. Fairness Analysis & Mitigation
        print("\n--- 2. Fairness & Mitigation ---")
        ffe = FairFeatureEngineer()
        
        # Train base model
        X = df_clean.drop(columns=[target])
        y = df_clean[target]
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=SEED)
        
        from src.core.explainable_model_builder import ExplainableModelBuilder
        emb = ExplainableModelBuilder()
        base_res = emb.auto_build(X_train, y_train)
        base_clf = base_res['model']
        print(f"ExplainableModelBuilder selected: {type(base_clf).__name__}")
        
        is_regression = emb.problem_type == 'regression'
        
        if is_regression:
            print("\nRegression task detected. Bypassing Disparate Impact calculation.")
            di_before = np.nan
            di_passive = np.nan
            active_di = np.nan
        else:
            preds_before = base_clf.predict(pd.DataFrame(emb.transform(X_test), columns=X_test.columns))
            groups = X_test[sensitive].unique()
            pr_before = {g: preds_before[X_test[sensitive] == g].mean() for g in groups}
            counts_before = {g: sum(X_test[sensitive] == g) for g in groups}
            di_before = min(pr_before.values()) / max(pr_before.values()) if pr_before and max(pr_before.values()) > 0 else 0
            
            print(f"Base Disparate Impact (DI): {di_before:.3f}")
            print("  Base Prediction Rates by Group:")
            for g in groups:
                print(f"    Group {g} (N={counts_before[g]}): Rate={pr_before[g]:.3f}")
            
            # Passive Pareto Mitigation
            res = ffe.select_fair_features(df_clean, target, sensitive)
            kept_features = res['selected_features']
            
            if sensitive not in kept_features:
                kept_features.append(sensitive)
                
            X_train_passive = X_train[kept_features]
            X_test_passive = X_test[kept_features]
            
            passive_emb = ExplainableModelBuilder()
            passive_res = passive_emb.auto_build(X_train_passive, y_train)
            passive_clf = passive_res['model']
            
            preds_passive = passive_clf.predict(pd.DataFrame(passive_emb.transform(X_test_passive), columns=X_test_passive.columns))
            pr_passive = {g: preds_passive[X_test_passive[sensitive] == g].mean() for g in groups}
            di_passive = min(pr_passive.values()) / max(pr_passive.values()) if max(pr_passive.values()) > 0 else 0
            
            print(f"Passive (Pareto) DI: {di_passive:.3f} (Kept {len(kept_features)}/{len(X.columns)} features)")
            print("  Passive Prediction Rates by Group:")
            for g in groups:
                print(f"    Group {g} (N={counts_before[g]}): Rate={pr_passive[g]:.3f}")
            
            # Active Mitigation (Explicit Call, not auto-escalation)
            active_di = None
            # We simulate explicit caller intention via a flag (e.g. user_requested_active = True)
            user_requested_active = True and not skip_active_mitigation
            if user_requested_active:
                print("Executing explicit active mitigation request...")
                from sklearn.base import clone
                
                X_train_scaled = pd.DataFrame(emb.transform(X_train), columns=X_train.columns)
                active_clf = ffe.apply_active_mitigation(
                    estimator=clone(base_clf),
                    X_train=X_train_scaled,
                    y_train=y_train,
                    sensitive_train=X_train[sensitive],
                    constraint="demographic_parity"
                )
                preds_active = active_clf.predict(pd.DataFrame(emb.transform(X_test), columns=X_test.columns))
                pr_active = {g: preds_active[X_test[sensitive] == g].mean() for g in groups}
                active_di = min(pr_active.values()) / max(pr_active.values()) if max(pr_active.values()) > 0 else 0
                print(f"Active (Fairlearn) DI: {active_di:.3f}")
                print("  Active Prediction Rates by Group:")
                for g in groups:
                    print(f"    Group {g} (N={counts_before[g]}): Rate={pr_active[g]:.3f}")
            
        # 3. Temporal Explainer (Simulated Epochs for Tree model)
        print("\n--- 3. Temporal Explainer (Kendall Tau) ---")
        from src.core.temporal_explainer import TemporalExplainer
        
        te = TemporalExplainer()
        X_test_sample = X_test.head(50)
        
        # Simulate 5 epochs by training on increasing data subsets
        from sklearn.ensemble import RandomForestRegressor
        for epoch in range(1, 6):
            frac = epoch * 0.2
            subset_size = int(len(X_train) * frac)
            
            # Use ExplainableModelBuilder to transform raw data to numeric
            X_sub = pd.DataFrame(emb.transform(X_train.iloc[:subset_size]), columns=X_train.columns)
            y_sub = emb.transform_target(y_train.iloc[:subset_size])
            
            if is_regression:
                clf_epoch = RandomForestRegressor(n_estimators=50, random_state=SEED, max_depth=10)
            else:
                clf_epoch = RandomForestClassifier(n_estimators=50, random_state=SEED, max_depth=10)
            clf_epoch.fit(X_sub, y_sub)
            
            # Track this epoch using TemporalExplainer
            te.track_epoch(clf_epoch, X_test_sample, epoch)
        
        # Get evolution summary
        evolution = te.get_evolution_summary()
        critical_moments = evolution['critical_moments']
        
        print(f"Critical Moments Detected: {len(critical_moments)}")
        for cm in critical_moments:
            print(f"  - Epoch {cm['epoch']}: {cm['description']}")
            
        return {
            'dataset': name,
            'initial_health': health_report['overall_score'],
            'di_before': di_before,
            'di_passive': di_passive,
            'di_active': active_di,
            'critical_moments': len(critical_moments)
        }
    except Exception as e:
        print(f"Error evaluating {name}: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--skip-active-mitigation', action='store_true', 
                        help='Skip active mitigation for determinism testing (ExponentiatedGradient is non-deterministic)')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    args = parser.parse_args()
    
    SEED = args.seed
    random.seed(SEED)
    np.random.seed(SEED)
    
    datasets = ['adult', 'compas', 'german', 'framingham', 'california_housing', 'medical_cost', 'ibm_hr', 'student_performance']
    results = []
    
    # Create results dir
    os.makedirs(os.path.join(os.path.dirname(__file__), '..', 'results'), exist_ok=True)
    
    for ds in datasets:
        res = evaluate_dataset(ds, skip_active_mitigation=args.skip_active_mitigation)
        if res:
            results.append(res)
            
    print("\n\n" + "="*50)
    print("WORLD-CLASS BENCHMARK SUMMARY")
    print("="*50)
    df_res = pd.DataFrame(results)
    print(df_res.to_string(index=False))
    
    df_res.to_csv(os.path.join(os.path.dirname(__file__), '..', 'results', f'world_class_benchmarks_seed_{SEED}.csv'), index=False)
    print(f"\nResults saved to results/world_class_benchmarks_seed_{SEED}.csv")
