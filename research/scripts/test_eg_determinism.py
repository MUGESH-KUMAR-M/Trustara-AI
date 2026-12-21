"""
Test ExponentiatedGradient determinism in isolation
Run twice with identical seeded input and diff predictions
"""
import os
import sys
import numpy as np
import random
import pandas as pd

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from sklearn.ensemble import RandomForestClassifier
from sklearn.datasets import make_classification
from sklearn.preprocessing import StandardScaler
from sklearn.utils import check_random_state

try:
    from fairlearn.reductions import ExponentiatedGradient, DemographicParity
    HAS_FAIRLEARN = True
except ImportError:
    HAS_FAIRLEARN = False
    print("Fairlearn not installed - skipping test")

def test_exponentiated_gradient_determinism():
    """Test if ExponentiatedGradient produces identical predictions twice"""
    if not HAS_FAIRLEARN:
        return False
    
    print("Testing ExponentiatedGradient determinism...")
    
    # Create deterministic synthetic data
    X, y = make_classification(
        n_samples=1000, n_features=10, n_informative=5,
        random_state=SEED, n_classes=2
    )
    rng = np.random.default_rng(SEED)
    sensitive = rng.integers(0, 2, size=len(X))
    
    # Scale features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    # Base model
    base_model = RandomForestClassifier(
        n_estimators=50, max_depth=5, random_state=SEED, n_jobs=1
    )
    
    # Run 1
    print("Run 1...")
    constraint1 = DemographicParity()
    mitigator1 = ExponentiatedGradient(
        estimator=base_model,
        constraints=constraint1,
        eps=0.01,
        max_iter=10
    )
    mitigator1.fit(X_scaled, y, sensitive_features=sensitive)
    preds1 = mitigator1.predict(X_scaled)
    
    # Run 2 (identical setup)
    print("Run 2...")
    base_model2 = RandomForestClassifier(
        n_estimators=50, max_depth=5, random_state=SEED, n_jobs=1
    )
    constraint2 = DemographicParity()
    mitigator2 = ExponentiatedGradient(
        estimator=base_model2,
        constraints=constraint2,
        eps=0.01,
        max_iter=10
    )
    mitigator2.fit(X_scaled, y, sensitive_features=sensitive)
    preds2 = mitigator2.predict(X_scaled)
    
    # Compare
    identical = np.array_equal(preds1, preds2)
    diff_count = (preds1 != preds2).sum()
    
    print(f"Predictions identical: {identical}")
    print(f"Different predictions: {diff_count}/{len(preds1)}")
    
    if not identical:
        print("WARNING: ExponentiatedGradient is NOT deterministic even with random_state=SEED")
        print("This may be due to Fairlearn's internal RNG not being fully controlled")
        return False
    else:
        print("PASS: ExponentiatedGradient is deterministic with random_state=SEED")
        return True

if __name__ == "__main__":
    result = test_exponentiated_gradient_determinism()
    sys.exit(0 if result else 1)
