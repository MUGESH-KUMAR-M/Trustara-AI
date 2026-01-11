"""
Visualizations for model explanations
"""

import matplotlib.pyplot as plt
import numpy as np


class ExplanationVisualizer:
    """
    Create explanation visualizations
    """
    
    @staticmethod
    def plot_feature_importance(importance_dict: dict, top_k: int = 10):
        """Plot feature importance"""
        # Sort and select top k
        sorted_items = sorted(importance_dict.items(), key=lambda x: x[1], reverse=True)[:top_k]
        features, importances = zip(*sorted_items)
        
        plt.figure(figsize=(10, 6))
        plt.barh(range(len(features)), importances)
        plt.yticks(range(len(features)), features)
        plt.xlabel('Importance')
        plt.title(f'Top {top_k} Feature Importances')
        plt.tight_layout()
        return plt.gcf()