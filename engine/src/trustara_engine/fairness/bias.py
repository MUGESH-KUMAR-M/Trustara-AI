"""
Detect bias in data and model predictions
"""

import pandas as pd
import numpy as np
from typing import Dict, List


class BiasDetector:
    """
    Detect various types of bias in datasets
    """
    
    def __init__(self):
        self.bias_report = {}
    
    def check_class_imbalance(
        self,
        df: pd.DataFrame,
        target_col: str
    ) -> Dict:
        """
        Check for severe class imbalance
        """
        if df.empty:
            return {
                'is_imbalanced': False,
                'ratio': 0.0,
                'distribution': {},
                'severity': 'LOW'
            }

        value_counts = df[target_col].value_counts()
        
        if value_counts.empty:
             return {
                'is_imbalanced': False,
                'ratio': 0.0,
                'distribution': {},
                'severity': 'LOW'
            }

        percentages = (value_counts / len(df)) * 100
        
        min_class = percentages.min()
        max_class = percentages.max()
        
        if min_class == 0:
            imbalance_ratio = 100.0 # Treat as max imbalance if a class exists but has 0 representation (unlikely with value_counts but possible in some series contexts)
        else:
            imbalance_ratio = max_class / min_class
        
        is_imbalanced = imbalance_ratio > 3  # Threshold
        
        return {
            'is_imbalanced': bool(is_imbalanced),
            'ratio': float(imbalance_ratio),
            'distribution': {str(k): float(v) for k, v in percentages.items()},
            'severity': 'HIGH' if imbalance_ratio > 10 else 'MODERATE' if imbalance_ratio > 3 else 'LOW'
        }
    
    def check_demographic_parity(
        self,
        predictions: np.ndarray,
        sensitive_attribute: np.ndarray
    ) -> Dict:
        """
        Check if predictions are fair across groups
        """
        groups = np.unique(sensitive_attribute)
        
        positive_rates = {}
        for group in groups:
            mask = sensitive_attribute == group
            positive_rate = predictions[mask].mean()
            positive_rates[str(group)] = float(positive_rate)
        
        max_disparity = max(positive_rates.values()) - min(positive_rates.values())
        
        return {
            'positive_rates': positive_rates,
            'max_disparity': float(max_disparity),
            'is_fair': float(max_disparity) < 0.1  # 10% threshold
        }