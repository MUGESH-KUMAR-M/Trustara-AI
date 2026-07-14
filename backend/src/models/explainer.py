"""
Model explanation utilities
Optimized for production scale (TreeSHAP / KMeans background compression)
"""

import numpy as np
import shap
from typing import Dict, Any


class ModelExplainer:
    """
    Generate explanations for model predictions
    """
    
    def __init__(self, model, X_train):
        self.model = model
        self.X_train = X_train
        self.explainer = None
        
    def initialize_shap(self):
        """Initialize SHAP explainer"""
        try:
            # Check if model is tree-based
            is_tree = False
            try:
                from sklearn.tree import BaseDecisionTree
                from sklearn.ensemble._base import BaseEnsemble
                is_tree = isinstance(self.model, (BaseDecisionTree, BaseEnsemble))
            except ImportError:
                pass
                
            if not is_tree:
                try:
                    import xgboost as _xgb
                    is_tree = isinstance(self.model, _xgb.XGBModel)
                except ImportError:
                    pass
            if not is_tree:
                try:
                    import lightgbm as _lgb
                    is_tree = isinstance(self.model, _lgb.LGBMModel)
                except ImportError:
                    pass
                    
            if is_tree:
                # TreeSHAP is orders of magnitude faster
                self.explainer = shap.TreeExplainer(self.model)
            else:
                # Use KMeans for background compression to solve KernelExplainer bottleneck
                background_summary = shap.kmeans(self.X_train, min(10, len(self.X_train)))
                predict_fn = getattr(self.model, 'predict_proba', self.model.predict)
                self.explainer = shap.KernelExplainer(predict_fn, background_summary)
                
        except Exception as e:
            print(f"SHAP initialization failed: {e}")
    
    def explain_instance(self, instance: np.ndarray) -> Dict:
        """
        Explain single prediction
        """
        if self.explainer is None:
            self.initialize_shap()
        
        if self.explainer:
            instance_reshaped = instance.reshape(1, -1)
            # TreeExplainer and KernelExplainer can handle shap_values call
            try:
                shap_values = self.explainer.shap_values(instance_reshaped, check_additivity=False)
            except TypeError:
                shap_values = self.explainer.shap_values(instance_reshaped)
                
            base_value = self.explainer.expected_value
            
            # Extract positive class if multi-class (common in classification)
            if isinstance(shap_values, list):
                shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]
            if isinstance(base_value, (list, np.ndarray)) and len(base_value) > 1:
                base_value = base_value[1]
            elif isinstance(base_value, (list, np.ndarray)):
                base_value = base_value[0]
                
            return {
                'shap_values': shap_values[0].tolist() if isinstance(shap_values, np.ndarray) else shap_values[0],
                'base_value': float(base_value),
                'data': instance.tolist() if isinstance(instance, np.ndarray) else instance
            }
        
        return {}