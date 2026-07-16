import sys
import os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from fairlearn.reductions import ExponentiatedGradient, DemographicParity
import random

SEED = 42

def run_isolated(run_idx):
    # Set global seeds
    random.seed(SEED)
    np.random.seed(SEED)
    
    # Generate deterministic dummy data
    rng = np.random.RandomState(SEED)
    X = pd.DataFrame(rng.randn(100, 3), columns=['f1', 'f2', 'f3'])
    y = pd.Series(rng.randint(0, 2, 100))
    sensitive = pd.Series(rng.randint(0, 2, 100))
    
    # Base estimator with seed
    base_est = LogisticRegression(random_state=SEED)
    
    # ExponentiatedGradient doesn't take a random_state parameter directly.
    mitigator = ExponentiatedGradient(
        estimator=base_est,
        constraints=DemographicParity(),
        max_iter=50
    )
    
    mitigator.fit(X, y, sensitive_features=sensitive)
    preds = mitigator.predict(X)
    return preds

print("Running ExponentiatedGradient Run 1...")
preds1 = run_isolated(1)

print("Running ExponentiatedGradient Run 2...")
preds2 = run_isolated(2)

if np.array_equal(preds1, preds2):
    print("SUCCESS: ExponentiatedGradient predictions are perfectly identical.")
else:
    print("FAILURE: ExponentiatedGradient predictions differ despite global seeding.")
    diff_count = np.sum(preds1 != preds2)
    print(f"Differences found in {diff_count}/{len(preds1)} predictions.")
