"""
Monitor data drift over time
"""

import pandas as pd
import numpy as np
from scipy import stats
from typing import Dict


class DriftMonitor:
    """
    Detect statistical drift in data distributions
    """
    
    def __init__(self):
        self.baseline = None
    
    def set_baseline(self, df: pd.DataFrame):
        """Set baseline distribution"""
        self.baseline = df.copy()
    
    def detect_drift(
        self,
        current_df: pd.DataFrame,
        threshold: float = 0.05
    ) -> Dict:
        """
        Detect drift using statistical tests
        """
        if self.baseline is None:
            raise ValueError("Baseline not set. Call set_baseline() first.")
        
        drift_report = {}
        
        numeric_cols = current_df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            if col not in self.baseline.columns:
                continue
            
            # Kolmogorov-Smirnov test
            statistic, p_value = stats.ks_2samp(
                self.baseline[col].dropna(),
                current_df[col].dropna()
            )
            
            drift_detected = p_value < threshold
            
            drift_report[col] = {
                'statistic': statistic,
                'p_value': p_value,
                'drift_detected': drift_detected
            }
        
        return drift_report