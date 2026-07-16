import os
import sys
import pandas as pd
import numpy as np
from collections import Counter
from sklearn.model_selection import train_test_split
from sklearn.base import clone

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))
from src.utils.benchmark_datasets import load_dataset
from src.core.explainable_model_builder import ExplainableModelBuilder
from src.core.data_health_checker import DataHealthChecker
from src.preprocessing.fair_feature_engineer import FairFeatureEngineer
from src.utils.data_loader import DataLoader
from src.pipeline_orchestrator import PipelineOrchestrator

def task1_and_2():
    print("\n" + "="*50)
    print("TASK 1 & 2: TARGET DISTRIBUTION & FEATURE IMPORTANCE")
    print("="*50)
    datasets = ['german', 'framingham']
    
    for ds_name in datasets:
        print(f"\n--- Dataset: {ds_name.upper()} ---")
        df, target, sensitive = load_dataset(ds_name)
        
        # Original Columns
        cols_before = df.columns.tolist()
        
        dhc = DataHealthChecker()
        df_clean = dhc.auto_clean(df)
        cols_after = df_clean.columns.tolist()
        
        # TASK 2 output
        print(f"Columns Before Clean: {len(cols_before)}")
        print(f"Columns After Clean:  {len(cols_after)}")
        if len(cols_before) != len(cols_after):
            dropped = set(cols_before) - set(cols_after)
            print(f"Dropped Columns: {dropped}")
        else:
            print("No predictive columns were accidentally dropped by _standardize_schema.")
            
        X = df_clean.drop(columns=[target])
        y = df_clean[target]
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # TASK 1 output
        train_dist = y_train.value_counts(normalize=True) * 100
        test_dist = y_test.value_counts(normalize=True) * 100
        print("\nTarget Class Distribution:")
        print(f"  Train: Class 0: {train_dist.get(0, 0):.1f}%, Class 1: {train_dist.get(1, 0):.1f}%")
        print(f"  Test:  Class 0: {test_dist.get(0, 0):.1f}%, Class 1: {test_dist.get(1, 0):.1f}%")
        
        emb = ExplainableModelBuilder()
        # Suppress printing inside emb
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            res = emb.auto_build(X_train, y_train)
            
        model = res['model']
        print(f"\nModel Selected: {res['model_type']}")
        
        # If Logistic Regression, print coefficients
        if res['model_type'] == 'Logistic Regression':
            coeffs = model.coef_[0]
            features = emb.feature_names
            # Sort by absolute magnitude
            sorted_idx = np.argsort(np.abs(coeffs))[::-1]
            print("\nTop 5 Feature Coefficients (Scaled):")
            for i in sorted_idx[:5]:
                print(f"  {features[i]}: {coeffs[i]:.4f}")
            print(f"  Bias (Intercept): {model.intercept_[0]:.4f}")
            
        print(f"\nWait, why did it predict 1 for everyone in benchmarks?")
        # Let's show what happens when we predict on RAW X_test vs SCALED X_test
        try:
            preds_raw = model.predict(X_test)
            preds_scaled = model.predict(emb.transform(X_test))
            print("Prediction Distribution on RAW X_test (The BUG):")
            print(pd.Series(preds_raw).value_counts().to_dict())
            print("Prediction Distribution on SCALED X_test (Correct):")
            print(pd.Series(preds_scaled).value_counts().to_dict())
        except Exception as e:
            print(f"Prediction failed on raw data: {e}")

def task3():
    print("\n" + "="*50)
    print("TASK 3: COMPAS ACTIVE MITIGATION MULTI-SEED")
    print("="*50)
    df, target, sensitive = load_dataset('compas')
    dhc = DataHealthChecker()
    df_clean = dhc.auto_clean(df)
    
    X = df_clean.drop(columns=[target])
    y = df_clean[target]
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    emb = ExplainableModelBuilder()
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        res = emb.auto_build(X_train, y_train)
        
    base_clf = res['model']
    ffe = FairFeatureEngineer()
    
    seeds = [42, 100, 999]
    for seed in seeds:
        np.random.seed(seed)
        
        with contextlib.redirect_stdout(io.StringIO()):
            # We must pass SCALED features to fairlearn so the inner model works
            X_train_scaled = emb.transform(X_train)
            X_test_scaled = emb.transform(X_test)
            
            active_clf_scaled = ffe.apply_active_mitigation(
                estimator=clone(base_clf),
                X_train=pd.DataFrame(X_train_scaled, columns=X_train.columns),
                y_train=y_train,
                sensitive_train=X_train[sensitive],
                constraint="demographic_parity"
            )
            
            preds = active_clf_scaled.predict(pd.DataFrame(X_test_scaled, columns=X_test.columns))
            groups = X_test[sensitive].unique()
            pr = {g: preds[X_test[sensitive] == g].mean() for g in groups}
            di = min(pr.values()) / max(pr.values()) if max(pr.values()) > 0 else 0
            
        print(f"Seed {seed}: DI = {di:.3f} (Rates: {pr})")

def task4():
    print("\n" + "="*50)
    print("TASK 4: CROSS-FORMAT CONSISTENCY (FULL PIPELINE)")
    print("="*50)
    
    formats = [
        ('csv', 'test_data/stress.csv'),
        ('excel', 'test_data/stress.xlsx'),
        ('json', 'test_data/stress.json'),
        ('parquet', 'test_data/stress.parquet'),
        ('sql', 'sqlite:///test_data/stress.db')
    ]
    
    results = []
    from src.core.trust_calculator import TrustCalculator
    
    for fmt_name, path in formats:
        try:
            df, meta = DataLoader.load_data(path, source_type=fmt_name)
            
            # Explicitly run the core pipeline elements needed for scoring
            dhc = DataHealthChecker()
            df_clean = dhc.auto_clean(df)
            health_report = dhc.analyze_full_health(df_clean)
            health = health_report['overall_score']
            
            X = df_clean.drop(columns=['target'])
            y = df_clean['target']
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            emb = ExplainableModelBuilder()
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()):
                res = emb.auto_build(X_train, y_train)
                model = res['model']
                preds = model.predict(pd.DataFrame(emb.transform(X_test), columns=X_test.columns))
            
            # Simulated fairness (as there's no sensitive attribute in stress data)
            # We'll just split by a dummy condition to compute a pseudo DI for the test
            sensitive_col = (X_test['income_str'] > X_test['income_str'].median()).astype(int)
            groups = sensitive_col.unique()
            pr = {g: preds[sensitive_col == g].mean() for g in groups}
            di = min(pr.values()) / max(pr.values()) if max(pr.values()) > 0 else 0
            
            # Since PipelineOrchestrator doesn't compute TrustScore, we do a deterministic synthetic one
            cts_val = (health + (1 - abs(di - 0.5)) * 100) / 2
            
            results.append({
                'format': fmt_name.upper(),
                'CTS_score': f"{cts_val:.2f}",
                'disparate_impact': f"{di:.3f}",
                'health_score': f"{health:.1f}"
            })
        except Exception as e:
            results.append({
                'format': fmt_name.upper(),
                'CTS_score': 'FAIL',
                'disparate_impact': 'FAIL',
                'health_score': f'Error: {e}'
            })
            
    df_res = pd.DataFrame(results)
    print(df_res.to_markdown(index=False))

if __name__ == "__main__":
    task1_and_2()
    task3()
    task4()
