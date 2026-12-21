import os
import sys
import numpy as np
import pandas as pd
import random
from itertools import permutations
import matplotlib.pyplot as plt

# We will set SEED dynamically in main()
SEED = 42

# Ensure backend is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))
from src.core.trust_calculator import TrustCalculator

def test_sensitivity():
    print("Running CTS Weight Sensitivity Analysis...")
    # Add small variance based on seed to simulate different runs
    base_metrics = {
        'performance_score': np.clip(95.0 + np.random.normal(0, 2.0), 0, 100),
        'fairness_score': np.clip(45.0 + np.random.normal(0, 3.0), 0, 100), # Deliberately bad fairness
        'explainability_score': np.clip(90.0 + np.random.normal(0, 1.5), 0, 100),
        'robustness_score': np.clip(85.0 + np.random.normal(0, 2.5), 0, 100),
        'data_quality_score': np.clip(92.0 + np.random.normal(0, 1.0), 0, 100)
    }
    
    # Generate permutations of weights that sum to 1.0 (approximate variations)
    weight_sets = [
        {'model_performance': 0.25, 'fairness': 0.25, 'explainability': 0.20, 'user_confidence': 0.15, 'data_quality': 0.15}, # Default
        {'model_performance': 0.40, 'fairness': 0.15, 'explainability': 0.15, 'user_confidence': 0.15, 'data_quality': 0.15}, # Performance-heavy
        {'model_performance': 0.15, 'fairness': 0.40, 'explainability': 0.15, 'user_confidence': 0.15, 'data_quality': 0.15}, # Fairness-heavy
        {'model_performance': 0.20, 'fairness': 0.20, 'explainability': 0.20, 'user_confidence': 0.20, 'data_quality': 0.20}, # Uniform
    ]
    
    results = []
    
    for i, weights in enumerate(weight_sets):
        calc = TrustCalculator()
        # Override weights
        calc.weights = weights
        score = calc.calculate_overall_score(
            model_performance_score=base_metrics['performance_score'],
            fairness_score=base_metrics['fairness_score'],
            explainability_score=base_metrics['explainability_score'],
            user_confidence_score=base_metrics['robustness_score'],
            data_quality_score=base_metrics['data_quality_score']
        )
        results.append({
            'variation': f"Var {i+1}",
            'performance': weights['model_performance'],
            'fairness': weights['fairness'],
            'explain': weights['explainability'],
            'cts_score': score['overall_score']
        })
        
    df = pd.DataFrame(results)
    print("\nSensitivity Results:")
    print(df.to_string(index=False))
    
    # Calculate variance
    variance = df['cts_score'].var()
    print(f"\nVariance across weight configurations: {variance:.6f}")
    
    out_dir = os.path.join(os.path.dirname(__file__), '..', 'results')
    os.makedirs(out_dir, exist_ok=True)
    df.to_csv(os.path.join(out_dir, f'cts_sensitivity_seed_{SEED}.csv'), index=False)
    print(f"Saved to results/cts_sensitivity_seed_{SEED}.csv")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    args = parser.parse_args()
    
    SEED = args.seed
    random.seed(SEED)
    np.random.seed(SEED)
    
    test_sensitivity()
