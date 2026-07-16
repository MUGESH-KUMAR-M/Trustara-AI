import sys
sys.path.append('d:/Trust-AI')

import pandas as pd
from backend.src.core.data_loader import DataLoader
from backend.src.core.model_builder import ExplainableModelBuilder
from sklearn.model_selection import train_test_split
from collections import Counter

print('Running Item 1 checks...')
for dset in ['german_credit', 'framingham']:
    try:
        df = DataLoader.load_benchmark(dset)
        target = 'risk' if dset == 'german_credit' else 'TenYearCHD'
        X = df.drop(columns=[target])
        y = df[target]
        
        # Data loader usually returns strings or numeric. Let's get dummies.
        X = pd.get_dummies(X, drop_first=True)
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        print(f'\n=== {dset.upper()} ===')
        print('Train Target Distribution:', dict(Counter(y_train)))
        print('Test Target Distribution:', dict(Counter(y_test)))
        
        builder = ExplainableModelBuilder()
        model, metrics = builder.train_model(X_train, y_train, X_test, y_test)
        
        # Predict on test
        preds = builder.model.predict(X_test) if hasattr(builder, 'model') else model.predict(X_test)
        print('Test Predictions Distribution:', dict(Counter(preds)))
        print('Feature Importances:')
        if hasattr(builder, 'get_feature_importances'):
            try:
                imps = builder.get_feature_importances()
                if isinstance(imps, dict):
                    print(list(imps.items())[:5])
                else:
                    print(imps[:5])
            except Exception as e:
                print('Could not get importances:', e)
    except Exception as e:
        print(f"Error on {dset}: {e}")
