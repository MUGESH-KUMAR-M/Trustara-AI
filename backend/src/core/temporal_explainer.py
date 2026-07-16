"""
Temporal Explainer - Track SHAP Evolution Over Time
INNOVATION: Understand how model decisions change during training
"""

import numpy as np
import pandas as pd
import random
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import shap
from scipy.stats import kendalltau
import logging

SEED = 42
random.seed(SEED)
np.random.seed(SEED)

logger = logging.getLogger(__name__)


class TemporalExplainer:
    """
    Track and analyze how SHAP values evolve during model training
    
    UNIQUE INNOVATION:
    - Tracks decision trajectory across training epochs
    - Detects critical moments when model changes behavior
    - Generates narrative explanations of model evolution
    """
    
    def __init__(self):
        self.shap_history: List[Dict] = []
        self.feature_names: List[str] = []
        self.critical_moments: List[Dict] = []
    
    def track_epoch(
        self,
        model,
        X_sample: pd.DataFrame,
        epoch: int,
        explainer_type: str = 'tree'
    ) -> Dict:
        """
        Track SHAP values at a specific epoch
        
        Args:
            model: Trained model at this epoch
            X_sample: Sample data for explanation (max 100 rows for performance)
            epoch: Current epoch number
            explainer_type: 'tree', 'linear', or 'kernel'
        
        Returns:
            {
                'epoch': int,
                'timestamp': str,
                'shap_values': {...},
                'feature_importance': {...},
                'sample_predictions': [...]
            }
        """
        try:
            # Limit sample size for performance
            if len(X_sample) > 100:
                X_sample = X_sample.sample(n=100, random_state=SEED)
            
            # Handle ExplainableModelBuilder wrapper
            if hasattr(model, 'model') and hasattr(model, 'transform') and hasattr(model, 'feature_names') and model.feature_names:
                available = [f for f in model.feature_names if f in X_sample.columns]
                if not available:
                    raise ValueError("The provided dataset has no features matching the model's training features.")
                X_proc = model.transform(X_sample[available])
                clf = model.model
                self.feature_names = available
            else:
                X_proc = X_sample
                clf = model
                self.feature_names = list(X_sample.columns)
            
            # Auto-detect the best SHAP explainer for the actual model type so that
            # e.g. LinearRegression/LogisticRegression never go through TreeExplainer.
            resolved_type = explainer_type
            if explainer_type == 'tree':
                try:
                    from sklearn.tree import BaseDecisionTree
                    from sklearn.ensemble._base import BaseEnsemble
                    is_tree = isinstance(clf, (BaseDecisionTree, BaseEnsemble))
                    # XGBoost and LightGBM are also natively tree-based (TreeExplainer works)
                    if not is_tree:
                        try:
                            import xgboost as _xgb
                            is_tree = is_tree or isinstance(clf, _xgb.XGBModel)
                        except ImportError:
                            pass
                    if not is_tree:
                        try:
                            import lightgbm as _lgb
                            is_tree = is_tree or isinstance(clf, _lgb.LGBMModel)
                        except ImportError:
                            pass
                    if not is_tree:
                        resolved_type = 'linear' if hasattr(clf, 'coef_') else 'kernel'
                except ImportError:
                    resolved_type = 'linear' if hasattr(clf, 'coef_') else 'kernel'

            # Create SHAP explainer
            if resolved_type == 'tree':
                explainer = shap.TreeExplainer(clf)
            elif resolved_type == 'linear':
                explainer = shap.LinearExplainer(clf, X_proc)
            else:
                explainer = shap.KernelExplainer(clf.predict, X_proc)

            # Calculate SHAP values
            if resolved_type == 'tree':
                shap_values = explainer.shap_values(X_proc, check_additivity=False)
            else:
                try:
                    shap_values = explainer.shap_values(X_proc)
                except TypeError:
                    # Some SHAP versions pass unexpected kwargs internally; retry bare.
                    shap_values = explainer(X_proc).values
            
            # Handle expected_value as potentially an array (multi-class)
            expected_value = explainer.expected_value
            if isinstance(expected_value, (list, np.ndarray)) and len(expected_value) > 1:
                expected_value = expected_value[1] # Choose positive class index
            elif isinstance(expected_value, (list, np.ndarray)):
                expected_value = expected_value[0]

            # Handle multi-class output for shap_values
            if isinstance(shap_values, list):
                # Binary or multi-class list format
                if len(shap_values) > 1:
                   shap_values = shap_values[1]  # Use positive class
                else:
                   shap_values = shap_values[0]
            elif isinstance(shap_values, np.ndarray) and len(shap_values.shape) == 3:
                # Shape (samples, features, classes)
                shap_values = shap_values[:, :, 1] if shap_values.shape[2] > 1 else shap_values[:, :, 0]
            
            # Calculate average absolute SHAP values (feature importance)
            avg_shap = np.abs(shap_values).mean(axis=0)
            
            feature_importance = {
                feature: float(importance)
                for feature, importance in zip(self.feature_names, avg_shap)
            }
            
            # Sort by importance
            feature_importance = dict(
                sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)
            )
            
            # Sample predictions with explanations
            sample_predictions = self._create_sample_predictions(
                X_sample.head(5),
                shap_values[:5],
                expected_value
            )
            
            # Create epoch record
            epoch_data = {
                'epoch': epoch,
                'timestamp': datetime.now().isoformat(),
                'shap_values': self._serialize_shap(shap_values),
                'feature_importance': feature_importance,
                'sample_predictions': sample_predictions,
                'top_features': list(feature_importance.keys())[:5]
            }
            
            # Store in history
            self.shap_history.append(epoch_data)
            
            # Detect critical moments
            if len(self.shap_history) > 1:
                self._detect_critical_moments()
            
            logger.info(f"✓ Tracked epoch {epoch}: Top feature = {list(feature_importance.keys())[0]}")
            
            return epoch_data
        
        except Exception as e:
            logger.error(f"Error tracking epoch {epoch}: {e}")
            return {
                'epoch': epoch,
                'timestamp': datetime.now().isoformat(),
                'error': str(e)
            }
    
    def _serialize_shap(self, shap_values: np.ndarray) -> Dict:
        """
        Convert SHAP array to serializable format (store averages)
        """
        # Store average SHAP values per feature
        avg_shap = shap_values.mean(axis=0)
        
        return {
            feature: float(value)
            for feature, value in zip(self.feature_names, avg_shap)
        }
    
    def _create_sample_predictions(
        self,
        X_sample: pd.DataFrame,
        shap_values: np.ndarray,
        base_value: float
    ) -> List[Dict]:
        """
        Create sample predictions with explanations
        """
        predictions = []
        
        for idx, (_, row) in enumerate(X_sample.iterrows()):
            # Top contributing features
            feature_contributions = []
            
            for feat_idx, feature in enumerate(self.feature_names):
                contribution = shap_values[idx][feat_idx]
                
                raw_val = row[feature]
                try:
                    display_val = float(raw_val)
                except (ValueError, TypeError):
                    display_val = str(raw_val)

                feature_contributions.append({
                    'feature': feature,
                    'value': display_val,
                    'shap_value': float(contribution),
                    'impact': 'increases' if contribution > 0 else 'decreases'
                })
            
            # Sort by absolute SHAP value
            feature_contributions = sorted(
                feature_contributions,
                key=lambda x: abs(x['shap_value']),
                reverse=True
            )
            
            predictions.append({
                'index': int(idx),
                'base_value': float(base_value),
                'top_contributors': feature_contributions[:3]
            })
        
        return predictions
    
    def _detect_critical_moments(self):
        """
        Detect when model significantly changes its decision logic
        
        CRITICAL MOMENT = When top features change significantly
        """
        if len(self.shap_history) < 2:
            return
        
        current = self.shap_history[-1]
        previous = self.shap_history[-2]
        
        # Compute Kendall tau rank correlation for all features
        # We need the ordered features by name to get ranks
        # Create a canonical list of features
        features = list(current['feature_importance'].keys())
        
        # Rank in current
        curr_ranks = []
        prev_ranks = []
        for feat in features:
            # We want rank where 1 is highest importance. 
            # Or we can just pass the importance values to kendalltau directly
            # since kendalltau compares the relative ordering of values.
            curr_ranks.append(current['feature_importance'].get(feat, 0))
            prev_ranks.append(previous['feature_importance'].get(feat, 0))
            
        tau, p_value = kendalltau(prev_ranks, curr_ranks)
        
        # Handle NaNs if importances are completely flat/zero
        if np.isnan(tau):
            tau = 1.0
            
        logger.debug(f"Epoch {current['epoch']} vs {previous['epoch']} tau={tau:.3f}")
            
        # If tau < 0.70, it's a critical moment (as per paper)
        if tau < 0.70:
            current_top5 = current['top_features']
            previous_top5 = previous['top_features']
            
            critical_moment = {
                'epoch': current['epoch'],
                'previous_epoch': previous['epoch'],
                'change_type': 'major_shift',
                'tau': tau,
                'p_value': p_value,
                'previous_top_features': previous_top5,
                'new_top_features': current_top5,
                'description': f"Rank correlation dropped to tau={tau:.2f}. " + self._generate_critical_moment_description(
                    previous_top5,
                    current_top5
                )
            }
            
            self.critical_moments.append(critical_moment)
            logger.warning(f"⚠️ Critical moment detected at epoch {current['epoch']} (tau={tau:.2f})")
    
    def _generate_critical_moment_description(
        self,
        old_features: List[str],
        new_features: List[str]
    ) -> str:
        """
        Generate human-readable description of the change
        """
        removed = set(old_features) - set(new_features)
        added = set(new_features) - set(old_features)
        
        desc = f"Model shifted focus: "
        
        if removed:
            desc += f"Reduced reliance on {', '.join(removed)}. "
        
        if added:
            desc += f"Started prioritizing {', '.join(added)}."
        
        return desc
    
    def get_evolution_summary(self) -> Dict:
        """
        Get summary of how model evolved
        
        Returns:
            {
                'total_epochs': int,
                'critical_moments': [...],
                'feature_evolution': {...},
                'narrative': str
            }
        """
        if not self.shap_history:
            return {
                'total_epochs': 0,
                'critical_moments': [],
                'feature_evolution': {},
                'narrative': 'No tracking data available'
            }
        
        # Track feature importance evolution
        feature_evolution = {}
        
        for feature in self.feature_names:
            evolution = []
            
            for epoch_data in self.shap_history:
                importance = epoch_data['feature_importance'].get(feature, 0)
                evolution.append({
                    'epoch': epoch_data['epoch'],
                    'importance': importance
                })
            
            feature_evolution[feature] = evolution
        
        # Generate narrative
        narrative = self._generate_narrative()
        
        return {
            'total_epochs': len(self.shap_history),
            'critical_moments': self.critical_moments,
            'feature_evolution': feature_evolution,
            'narrative': narrative,
            'initial_top_feature': self.shap_history[0]['top_features'][0] if self.shap_history else None,
            'final_top_feature': self.shap_history[-1]['top_features'][0] if self.shap_history else None
        }
    
    def _generate_narrative(self) -> str:
        """
        Generate natural language narrative of model evolution
        
        UNIQUE INNOVATION: Explain model learning journey
        """
        if not self.shap_history:
            return "No training history available."
        
        narrative = []
        
        # Opening
        initial = self.shap_history[0]
        final = self.shap_history[-1]
        
        narrative.append(
            f"Model training progressed through {len(self.shap_history)} epochs. "
        )
        
        # Initial state
        narrative.append(
            f"Initially, the model relied primarily on '{initial['top_features'][0]}' "
            f"({initial['feature_importance'][initial['top_features'][0]]:.3f} importance). "
        )
        
        # Critical moments
        if self.critical_moments:
            narrative.append(
                f"\n\nDuring training, {len(self.critical_moments)} significant shift(s) occurred: "
            )
            
            for moment in self.critical_moments:
                narrative.append(
                    f"\n- Epoch {moment['epoch']}: {moment['description']}"
                )
        else:
            narrative.append(
                "\n\nThe model maintained consistent feature priorities throughout training. "
            )
        
        # Final state
        narrative.append(
            f"\n\nBy the final epoch, the dominant feature was '{final['top_features'][0]}' "
            f"({final['feature_importance'][final['top_features'][0]]:.3f} importance). "
        )
        
        # Top 3 final features
        top3 = final['top_features'][:3]
        narrative.append(
            f"The model's decisions are now primarily driven by: "
            f"{', '.join(top3)}."
        )
        
        return ''.join(narrative)
    
    def get_consistency_score(self) -> float:
        """
        Calculate how consistent the model's explanations are
        
        Returns: 0-1 score (1 = perfect consistency)
        """
        if len(self.shap_history) < 2:
            return 1.0
        
        # Calculate average kendall tau correlation between consecutive epochs
        correlations = []
        
        for i in range(len(self.shap_history) - 1):
            curr_dict = self.shap_history[i]['feature_importance']
            next_dict = self.shap_history[i + 1]['feature_importance']
            
            features = list(curr_dict.keys())
            curr_vals = [curr_dict.get(f, 0) for f in features]
            next_vals = [next_dict.get(f, 0) for f in features]
            
            tau, _ = kendalltau(curr_vals, next_vals)
            if np.isnan(tau):
                tau = 1.0
            
            # Bound tau between 0 and 1 for consistency score mapping
            bounded_tau = max(0.0, float(tau))
            correlations.append(bounded_tau)
        
        return np.mean(correlations) if correlations else 1.0
