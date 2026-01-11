"""
Model explanation utilities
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
            self.explainer = shap.Explainer(self.model, self.X_train)
        except Exception as e:
            print(f"SHAP initialization failed: {e}")
    
    def explain_instance(self, instance: np.ndarray) -> Dict:
        """
        Explain single prediction
        """
        if self.explainer is None:
            self.initialize_shap()
        
        if self.explainer:
            shap_values = self.explainer(instance.reshape(1, -1))
            
            return {
                'shap_values': shap_values.values[0],
                'base_value': shap_values.base_values[0],
                'data': instance
            }
        
        return {}