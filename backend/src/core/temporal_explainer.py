"""
Temporal Explainer - Track SHAP Evolution Over Time
Optimized with Native Callbacks for LightGBM/XGBoost
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import shap
from scipy.stats import kendalltau
import logging

logger = logging.getLogger(__name__)


class TemporalShapCallback:
    """
    Native callback for LightGBM/XGBoost to capture SHAP at specific epochs
    Prevents computationally wasteful full-training replays.
    """
    def __init__(self, X_sample: pd.DataFrame, interval: int = 10):
        # Cap sample size to prevent bottleneck during training
        if len(X_sample) > 100:
            self.X_sample = X_sample.sample(n=100, random_state=42)
        else:
            self.X_sample = X_sample
            
        self.interval = interval
        self.shap_history: List[Dict] = []
        self.feature_names = list(self.X_sample.columns)
        
    def __call__(self, env):
        """LightGBM Callback Interface"""
        epoch = env.iteration
        model = env.model
        
        if epoch % self.interval == 0:
            self._capture_shap(model, epoch)
            
    def after_iteration(self, model, epoch, evals_log):
        """XGBoost Callback Interface"""
        if epoch % self.interval == 0:
            self._capture_shap(model, epoch)
        return False
            
    def _capture_shap(self, model, epoch):
        try:
            # Native TreeSHAP is highly optimized for intermediate steps
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(self.X_sample, check_additivity=False)
            
            if isinstance(shap_values, list):
                shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]
            elif isinstance(shap_values, np.ndarray) and len(shap_values.shape) == 3:
                shap_values = shap_values[:, :, 1] if shap_values.shape[2] > 1 else shap_values[:, :, 0]
                
            avg_shap = np.abs(shap_values).mean(axis=0)
            
            feature_importance = {
                feature: float(importance)
                for feature, importance in zip(self.feature_names, avg_shap)
            }
            
            feature_importance = dict(
                sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)
            )
            
            self.shap_history.append({
                'epoch': epoch,
                'timestamp': datetime.now().isoformat(),
                'feature_importance': feature_importance,
                'top_features': list(feature_importance.keys())[:5]
            })
            logger.info(f"Captured SHAP at epoch {epoch}")
        except Exception as e:
            logger.error(f"Failed to capture SHAP at epoch {epoch}: {e}")


class TemporalExplainer:
    """
    Analyzes tracked SHAP values from the callback history
    """
    
    def __init__(self, tau_threshold: float = 0.70):
        self.critical_moments: List[Dict] = []
        self.tau_threshold = tau_threshold
    
    def analyze_history(self, shap_history: List[Dict]) -> List[Dict]:
        """
        Detect critical moments in SHAP history using Kendall Tau
        """
        self.critical_moments = []
        
        if len(shap_history) < 2:
            return self.critical_moments
            
        for i in range(1, len(shap_history)):
            prev = shap_history[i-1]
            curr = shap_history[i]
            
            # Extract rankings for top features
            features = list(prev['feature_importance'].keys())
            
            prev_ranks = [list(prev['feature_importance'].keys()).index(f) for f in features]
            curr_ranks = [list(curr['feature_importance'].keys()).index(f) if f in curr['feature_importance'] else 999 for f in features]
            
            tau, p_value = kendalltau(prev_ranks, curr_ranks)
            
            if pd.isna(tau) or tau < self.tau_threshold:
                self.critical_moments.append({
                    'from_epoch': prev['epoch'],
                    'to_epoch': curr['epoch'],
                    'tau': float(tau) if not pd.isna(tau) else 0.0,
                    'top_features_before': prev['top_features'],
                    'top_features_after': curr['top_features']
                })
                
        return self.critical_moments
