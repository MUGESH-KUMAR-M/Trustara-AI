import numpy as np
import pandas as pd

def calculate_psi(expected: np.ndarray, actual: np.ndarray, buckets: int = 10) -> float:
    """
    Calculate the Population Stability Index (PSI) for a continuous variable.
    """
    if len(expected) == 0 or len(actual) == 0:
        return 0.0

    try:
        _, bins = pd.qcut(expected, q=buckets, retbins=True, duplicates='drop')
    except ValueError:
        bins = np.linspace(np.min(expected), np.max(expected), buckets + 1)
    
    bins[0] = -np.inf
    bins[-1] = np.inf
    
    expected_percents = np.histogram(expected, bins=bins)[0] / len(expected)
    actual_percents = np.histogram(actual, bins=bins)[0] / len(actual)
    
    def sub_zero(x):
        return np.where(x == 0, 0.0001, x)
    
    expected_percents = sub_zero(expected_percents)
    actual_percents = sub_zero(actual_percents)
    
    psi_values = (actual_percents - expected_percents) * np.log(actual_percents / expected_percents)
    return float(np.sum(psi_values))

def calculate_multivariate_psi(expected_df: pd.DataFrame, actual_df: pd.DataFrame, buckets: int = 10) -> float:
    """
    Calculate PSI for multiple features and return the maximum PSI observed.
    """
    psis = []
    for col in expected_df.columns:
        if expected_df[col].dtype == object or col == 'target':
            continue
        expected = expected_df[col].dropna().values
        actual = actual_df[col].dropna().values
        if len(expected) > 0 and len(actual) > 0:
            psis.append(calculate_psi(expected, actual, buckets))
        
    return max(psis) if psis else 0.0
