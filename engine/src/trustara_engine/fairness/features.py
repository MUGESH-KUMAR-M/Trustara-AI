"""
Fairness-Aware Feature Engineering
INNOVATION: Proactively prevent bias during feature creation
"""

import numpy as np
import pandas as pd
import random

SEED = 42
random.seed(SEED)
np.random.seed(SEED)
from typing import Dict, List, Tuple, Optional
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
import logging
from trustara_engine.fairness.pareto import ParetoOptimizer

try:
    from fairlearn.reductions import ExponentiatedGradient, DemographicParity, EqualizedOdds
    HAS_FAIRLEARN = True
except ImportError:
    HAS_FAIRLEARN = False

logger = logging.getLogger(__name__)


def _safe_scalar(val):
    """Convert a value to a JSON-serialisable scalar (float or str)."""
    try:
        return float(val)
    except (ValueError, TypeError):
        return str(val)


class FairFeatureEngineer:
    """
    Create features that maximize accuracy while minimizing bias
    
    UNIQUE INNOVATION:
    - Pareto optimization (accuracy vs fairness)
    - Bias amplification measurement per feature
    - Counterfactual fairness checks
    """
    
    def __init__(self):
        self.feature_scores: Dict[str, Dict] = {}
        self.pareto_frontier: List[Dict] = []
        self.bias_amplification: Dict[str, float] = {}
    
    def analyze_feature_fairness(
        self,
        df: pd.DataFrame,
        feature: str,
        target: str,
        sensitive_attribute: str
    ) -> Dict:
        """
        Analyze a single feature for fairness
        
        Args:
            df: DataFrame with data
            feature: Feature column to analyze
            target: Target column
            sensitive_attribute: Protected attribute (e.g., 'gender', 'race')
        
        Returns:
            {
                'feature': str,
                'correlation_with_target': float,
                'correlation_with_sensitive': float,
                'bias_amplification': float,
                'fairness_score': float,
                'recommendation': str
            }
        """
        try:
            # Encode any categorical columns to numeric before computing correlations
            def _to_numeric(series: pd.Series) -> pd.Series:
                if pd.api.types.is_numeric_dtype(series):
                    return series
                return pd.Series(
                    LabelEncoder().fit_transform(series.astype(str)),
                    index=series.index
                )

            feat_series = _to_numeric(df[feature])
            target_series = _to_numeric(df[target])
            sensitive_series = _to_numeric(df[sensitive_attribute])

            # Calculate correlations (NaN → 0 for constant/degenerate columns)
            corr_target = abs(feat_series.corr(target_series))
            corr_sensitive = abs(feat_series.corr(sensitive_series))
            corr_target = 0.0 if (corr_target != corr_target) else corr_target      # isnan check
            corr_sensitive = 0.0 if (corr_sensitive != corr_sensitive) else corr_sensitive
            
            # Bias amplification = correlation with sensitive attribute
            bias_amp = corr_sensitive
            
            # Fairness score = high utility, low bias
            # Score = correlation_with_target * (1 - correlation_with_sensitive)
            fairness_score = corr_target * (1 - corr_sensitive)
            
            # Recommendation
            if bias_amp > 0.5 and corr_target < 0.2:
                recommendation = "⛔ REMOVE - High bias, low utility"
            elif bias_amp > 0.3:
                recommendation = "⚠️ WARNING - Potential bias amplification"
            elif corr_target > 0.3 and bias_amp < 0.2:
                recommendation = "✅ KEEP - Good utility, low bias"
            else:
                recommendation = "💡 NEUTRAL - Moderate utility and bias"
            
            result = {
                'feature': feature,
                'correlation_with_target': float(corr_target),
                'correlation_with_sensitive': float(corr_sensitive),
                'bias_amplification': float(bias_amp),
                'fairness_score': float(fairness_score),
                'recommendation': recommendation
            }
            
            self.feature_scores[feature] = result
            self.bias_amplification[feature] = bias_amp
            
            return result
        
        except Exception as e:
            logger.error(f"Error analyzing feature {feature}: {e}")
            return {
                'feature': feature,
                'error': str(e),
                'recommendation': "❓ ERROR - Cannot analyze"
            }
    
    def select_fair_features(
        self,
        df: pd.DataFrame,
        target: str,
        sensitive_attribute: str,
        max_bias_threshold: float = 0.3,
        min_utility_threshold: float = 0.1
    ) -> Dict:
        """
        Select features using Pareto optimization (delegates to ParetoOptimizer utility)
        """
        optimizer = ParetoOptimizer()
        """
        Select features using Pareto optimization
        
        Args:
            df: DataFrame
            target: Target column
            sensitive_attribute: Protected attribute
            max_bias_threshold: Maximum acceptable bias amplification
            min_utility_threshold: Minimum correlation with target
        
        Returns:
            {
                'selected_features': [...],
                'rejected_features': [...],
                'pareto_frontier': [...],
                'summary': {...}
            }
        """
        # SAFEGUARD 1: Check sample sizes per demographic group
        val_counts = df[sensitive_attribute].value_counts()
        if val_counts.min() < 200:
            logger.warning(f"Insufficient data for safe correction: minimum subgroup size is {val_counts.min()} (needs 200). Skipping Pareto intervention.")
            feature_cols = [col for col in df.columns if col not in [target, sensitive_attribute]]
            return {
                'selected_features': feature_cols,
                'rejected_features': [],
                'pareto_frontier': [],
                'summary': {'skipped_due_to_small_n': True}
            }

        # Analyze all features (numeric AND categorical — encoding handled inside analyze_feature_fairness)
        feature_cols = [
            col for col in df.columns
            if col not in [target, sensitive_attribute]
        ]
        
        logger.info(f"Analyzing {len(feature_cols)} features for fairness...")
        
        for feature in feature_cols:
            self.analyze_feature_fairness(df, feature, target, sensitive_attribute)
        
        # Apply Pareto optimization
        selected_features = []
        rejected_features = []
        
        for feature, scores in self.feature_scores.items():
            if 'error' in scores:
                rejected_features.append({
                    'feature': feature,
                    'reason': 'analysis_error'
                })
                continue
            
            utility = scores['correlation_with_target']
            bias = scores['bias_amplification']
            
            # Pareto criteria:
            # 1. Utility >= min threshold
            # 2. Bias <= max threshold
            # 3. Among candidates, maximize fairness_score
            
            if utility >= min_utility_threshold and bias <= max_bias_threshold:
                selected_features.append({
                    'feature': feature,
                    'utility': utility,
                    'bias': bias,
                    'fairness_score': scores['fairness_score']
                })
            else:
                reason = []
                if utility < min_utility_threshold:
                    reason.append('low_utility')
                if bias > max_bias_threshold:
                    reason.append('high_bias')
                
                rejected_features.append({
                    'feature': feature,
                    'reason': ', '.join(reason),
                    'utility': utility,
                    'bias': bias
                })
        
        # Sort selected features by fairness score
        selected_features = sorted(
            selected_features,
            key=lambda x: x['fairness_score'],
            reverse=True
        )
        
        # Build Pareto frontier (trade-off curve)
        self._build_pareto_frontier(selected_features + rejected_features)
        
        # SAFEGUARD 2: Minimum feature retention (keep at least 50%)
        if len(selected_features) < len(feature_cols) / 2:
            logger.warning(f"Pareto selection too aggressive (kept {len(selected_features)}/{len(feature_cols)}). Forcing retention of top 50% features by utility.")
            all_valid = [f for f in (selected_features + rejected_features) if f.get('reason') != 'analysis_error']
            all_valid.sort(key=lambda x: x['utility'], reverse=True)
            keep_count = max(len(selected_features), int(len(feature_cols) / 2))
            selected_features = all_valid[:keep_count]
            rejected_features = all_valid[keep_count:]

        logger.info(
            f"✓ Feature selection: {len(selected_features)} kept, "
            f"{len(rejected_features)} rejected"
        )
        
        return {
            'selected_features': [f['feature'] for f in selected_features],
            'rejected_features': [
                {'feature': f['feature'], 'reason': f.get('reason', 'pareto_tradeoff')}
                for f in rejected_features
            ],
            'pareto_frontier': self.pareto_frontier,
            'summary': {
                'total_analyzed': len(feature_cols),
                'selected': len(selected_features),
                'rejected': len(rejected_features),
                'average_bias_reduction': self._calculate_bias_reduction(
                    selected_features,
                    rejected_features
                )
            }
        }

    def apply_active_mitigation(
        self,
        estimator,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        sensitive_train: pd.Series,
        constraint: str = "demographic_parity"
    ):
        """
        Apply active bias mitigation when passive feature suppression fails.
        Wraps the given estimator with Fairlearn's ExponentiatedGradient.
        
        Args:
            estimator: Base estimator (e.g., RandomForestClassifier)
            X_train: Training features
            y_train: Training labels
            sensitive_train: Sensitive attribute data for training
            constraint: 'demographic_parity' or 'equalized_odds'
            
        Returns:
            Fitted mitigated model.
        """
        if not HAS_FAIRLEARN:
            logger.warning("Fairlearn is not installed. Active mitigation cannot be applied. Install with `pip install fairlearn`.")
            return estimator
            
        logger.info(f"Applying active mitigation ({constraint}) using ExponentiatedGradient...")
        
        if constraint == "equalized_odds":
            fair_constraint = EqualizedOdds()
        else:
            fair_constraint = DemographicParity()
            
        mitigator = ExponentiatedGradient(
            estimator=estimator,
            constraints=fair_constraint,
            eps=0.01,
            max_iter=50
        )
        
        mitigator.fit(X_train, y_train, sensitive_features=sensitive_train)
        logger.info("✓ Active mitigation applied successfully.")
        return mitigator

    # Deprecated: _build_pareto_frontier is now handled by ParetoOptimizer, 
    # but we keep the method signature compatibility if needed or redirect logic.
    def _build_pareto_frontier(self, all_features: List[Dict]):
        # Implementation delegated to ParetoOptimizer in new workflow
        pass
    
    def _build_pareto_frontier(self, all_features: List[Dict]):
        """
        Build Pareto frontier for visualization
        """
        # Sort by utility (descending)
        sorted_features = sorted(
            all_features,
            key=lambda x: x.get('utility', 0),
            reverse=True
        )
        
        frontier = []
        min_bias_seen = float('inf')
        
        for feat in sorted_features:
            if 'utility' not in feat or 'bias' not in feat:
                continue
            
            bias = feat['bias']
            
            # Add to frontier if it has lower bias than previous
            if bias < min_bias_seen:
                frontier.append({
                    'feature': feat['feature'],
                    'utility': feat['utility'],
                    'bias': feat['bias']
                })
                min_bias_seen = bias
        
        self.pareto_frontier = frontier
    
    def _calculate_bias_reduction(
        self,
        selected: List[Dict],
        rejected: List[Dict]
    ) -> float:
        """
        Calculate average bias reduction from selection
        """
        if not selected:
            return 0.0
        
        all_features = selected + [
            r for r in rejected
            if 'utility' in r and 'bias' in r
        ]
        
        if not all_features:
            return 0.0
        
        avg_bias_all = np.mean([f['bias'] for f in all_features])
        avg_bias_selected = np.mean([f['bias'] for f in selected])
        
        reduction = (avg_bias_all - avg_bias_selected) / avg_bias_all * 100
        
        return max(0, reduction)
    
    def check_counterfactual_fairness(
        self,
        model,
        X: pd.DataFrame,
        sensitive_attribute: str,
        sample_size: int = 100
    ) -> Dict:
        """
        Check counterfactual fairness
        
        Question: "If person's protected attribute changed, would prediction change?"
        
        Args:
            model: Trained model
            X: Feature data
            sensitive_attribute: Protected attribute column
            sample_size: Number of samples to test
        
        Returns:
            {
                'fairness_violations': int,
                'violation_rate': float,
                'examples': [...]
            }
        """
        try:
            # Sample data
            X_sample = X.sample(n=min(sample_size, len(X)), random_state=SEED)

            # Create counterfactual data by flipping the sensitive attribute
            # while keeping everything else identical (raw, before encoding)
            X_counterfactual = X_sample.copy()
            if X_sample[sensitive_attribute].nunique() == 2:
                unique_vals = X_sample[sensitive_attribute].unique()
                flip_map = {unique_vals[0]: unique_vals[1], unique_vals[1]: unique_vals[0]}
                X_counterfactual[sensitive_attribute] = X_counterfactual[sensitive_attribute].map(flip_map)
            else:
                mode_val = X_sample[sensitive_attribute].mode()[0]
                X_counterfactual[sensitive_attribute] = mode_val

            # Encode all categorical columns so model.predict() receives numeric input
            def _encode_df(df_in: pd.DataFrame) -> pd.DataFrame:
                df_out = df_in.copy()
                for col in df_out.columns:
                    if not pd.api.types.is_numeric_dtype(df_out[col]):
                        df_out[col] = LabelEncoder().fit_transform(df_out[col].astype(str))
                return df_out

            # If the model has a transform method (ExplainableModelBuilder), prefer it
            if hasattr(model, 'transform') and hasattr(model, 'feature_names') and model.feature_names:
                # Filter to only the columns the model was trained on
                available = [f for f in model.feature_names if f in X_sample.columns]
                if not available:
                    raise ValueError("The provided dataset has no features matching the model's training features.")
                    
                X_orig_numeric = model.transform(X_sample[available])
                X_cf_numeric = model.transform(X_counterfactual[available])
                original_preds = model.model.predict(X_orig_numeric)
                counterfactual_preds = model.model.predict(X_cf_numeric)
            else:
                # model is a bare sklearn estimator — encode manually
                X_orig_encoded = _encode_df(X_sample)
                X_cf_encoded = _encode_df(X_counterfactual)
                original_preds = model.predict(X_orig_encoded)
                counterfactual_preds = model.predict(X_cf_encoded)
            
            # Count violations (predictions changed)
            violations = (original_preds != counterfactual_preds).sum()
            violation_rate = violations / len(X_sample)
            
            # Get examples of violations
            examples = []
            for idx, (orig, counter) in enumerate(zip(original_preds, counterfactual_preds)):
                if orig != counter and len(examples) < 5:
                    raw_orig = X_sample.iloc[idx][sensitive_attribute]
                    raw_cf = X_counterfactual.iloc[idx][sensitive_attribute]
                    examples.append({
                        'index': int(idx),
                        'original_prediction': _safe_scalar(orig),
                        'counterfactual_prediction': _safe_scalar(counter),
                        'original_sensitive_value': _safe_scalar(raw_orig),
                        'counterfactual_sensitive_value': _safe_scalar(raw_cf),
                    })
            
            result = {
                'total_tested': len(X_sample),
                'fairness_violations': int(violations),
                'violation_rate': float(violation_rate),
                'examples': examples,
                'interpretation': self._interpret_counterfactual_results(violation_rate)
            }
            
            logger.info(
                f"✓ Counterfactual fairness: {violation_rate*100:.1f}% violation rate"
            )
            
            return result
        
        except Exception as e:
            logger.error(f"Error in counterfactual fairness check: {e}")
            return {
                'error': str(e),
                'interpretation': 'Unable to perform counterfactual analysis'
            }
    
    def _interpret_counterfactual_results(self, violation_rate: float) -> str:
        """
        Interpret counterfactual fairness results
        """
        if violation_rate == 0:
            return "✅ EXCELLENT - Model is perfectly fair (predictions don't depend on protected attribute)"
        elif violation_rate < 0.1:
            return "✅ GOOD - Model shows minimal dependence on protected attribute"
        elif violation_rate < 0.3:
            return "⚠️ MODERATE - Some predictions influenced by protected attribute"
        else:
            return "⛔ POOR - Model heavily relies on protected attribute (address immediately)"
    
    def generate_fair_features_report(self) -> str:
        """
        Generate human-readable fairness report
        """
        if not self.feature_scores:
            return "No features analyzed yet."
        
        report = []
        
        report.append("# Fairness-Aware Feature Engineering Report\n")
        report.append("=" * 60 + "\n\n")
        
        # Summary stats
        total = len(self.feature_scores)
        high_bias = sum(1 for f in self.feature_scores.values() if f.get('bias_amplification', 0) > 0.3)
        low_bias = sum(1 for f in self.feature_scores.values() if f.get('bias_amplification', 0) < 0.1)
        
        report.append(f"Total Features Analyzed: {total}\n")
        report.append(f"High Bias Features (>0.3): {high_bias}\n")
        report.append(f"Low Bias Features (<0.1): {low_bias}\n\n")
        
        # Top fair features
        report.append("## Top 5 Fairest Features:\n")
        sorted_features = sorted(
            self.feature_scores.items(),
            key=lambda x: x[1].get('fairness_score', 0),
            reverse=True
        )
        
        for i, (feature, scores) in enumerate(sorted_features[:5], 1):
            report.append(
                f"{i}. {feature} - "
                f"Fairness: {scores.get('fairness_score', 0):.3f}, "
                f"Bias: {scores.get('bias_amplification', 0):.3f}\n"
            )
        
        # High bias features
        high_bias_features = [
            (f, s) for f, s in self.feature_scores.items()
            if s.get('bias_amplification', 0) > 0.3
        ]
        
        if high_bias_features:
            report.append("\n## ⚠️ Features with High Bias:\n")
            for feature, scores in high_bias_features:
                report.append(
                    f"- {feature}: Bias = {scores.get('bias_amplification', 0):.3f} "
                    f"({scores.get('recommendation', '')})\n"
                )
        
        return ''.join(report)
