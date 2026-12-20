import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Any

class ParetoOptimizer:
    """
    Optimizes for the best trade-off between Model Performance (Utility) 
    and Fairness (Bias Reduction) using Pareto Efficiency.
    """
    
    def __init__(self):
        pass

    def optimize(self, y_true: np.ndarray, y_proba: np.ndarray, sensitive_features: np.ndarray) -> Dict[str, Any]:
        """
        Find Pareto optimal thresholds for classification.
        
        Args:
            y_true: Ground truth labels (0/1)
            y_proba: Predicted probabilities
            sensitive_features: Array of sensitive attribute values (0/1 or categories)
            
        Returns:
            Dictionary containing optimal solutions and the pareto front data.
        """
        thresholds = np.linspace(0.01, 0.99, 50)
        results = []
        
        for thresh in thresholds:
            y_pred = (y_proba >= thresh).astype(int)
            
            # 1. Calculate Utility (Accuracy)
            accuracy = np.mean(y_true == y_pred)
            
            # 2. Calculate Fairness (Demographic Parity Difference)
            # P(y_pred=1 | sensitive=1) - P(y_pred=1 | sensitive=0)
            groups = np.unique(sensitive_features)
            if len(groups) < 2:
                dp_diff = 0.0
            else:
                rates = []
                for g in groups:
                    mask = (sensitive_features == g)
                    if np.sum(mask) > 0:
                        rate = np.mean(y_pred[mask])
                        rates.append(rate)
                    else:
                        rates.append(0.0)
                dp_diff = np.max(rates) - np.min(rates)
            
            # We want to MAXIMIZE Accuracy and MINIMIZE Fairness Gap (maximize 1 - gap)
            fairness_score = 1.0 - dp_diff
            
            results.append({
                'threshold': thresh,
                'accuracy': accuracy,
                'fairness': fairness_score,
                'utility': accuracy, # Alias for generic coordinate
                'bias': dp_diff
            })
            
        # Identify Pareto Front
        # A solution A dominates B if A.acc >= B.acc AND A.fair >= B.fair 
        # AND (A.acc > B.acc OR A.fair > B.fair)
        
        pareto_front = []
        for i, sol_i in enumerate(results):
            dominated = False
            for j, sol_j in enumerate(results):
                if i == j: continue
                
                if (sol_j['accuracy'] >= sol_i['accuracy'] and 
                    sol_j['fairness'] >= sol_i['fairness'] and
                    (sol_j['accuracy'] > sol_i['accuracy'] or sol_j['fairness'] > sol_i['fairness'])):
                    dominated = True
                    break
            
            if not dominated:
                pareto_front.append(sol_i)
                
        # Sort by threshold for clean plotting
        pareto_front.sort(key=lambda x: x['threshold'])
        
        return {
            "all_trials": results,
            "pareto_front": pareto_front,
            "best_balanced": sorted(pareto_front, key=lambda x: x['accuracy'] + x['fairness'])[-1] if pareto_front else None
        }

    def _calculate_dominance(self):
        """Internal helper for dominance checks"""
        pass
