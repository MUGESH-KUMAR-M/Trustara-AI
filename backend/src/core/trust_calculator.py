"""
Continuous Trust Score Calculator
Combines 5 dimensions into unified 0-100 score
"""

import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import pandas as pd


class TrustCalculator:
    """
    Calculates unified trust score from multiple dimensions
    
    Score Breakdown:
    - Data Quality (25%)
    - Model Performance (25%)
    - Explainability Consistency (20%)
    - Fairness (15%)
    - User Confidence (15%)
    """
    
    def __init__(self):
        self.weights = {
            'data_quality': 0.25,
            'model_performance': 0.25,
            'explainability': 0.20,
            'fairness': 0.15,
            'user_confidence': 0.15
        }
        
        self.thresholds = {
            'excellent': 80,
            'good': 60,
            'fair': 40,
            'poor': 0
        }
    
    def calculate_overall_score(
        self,
        data_quality_score: Optional[float],
        model_performance_score: Optional[float],
        explainability_score: Optional[float],
        fairness_score: Optional[float],
        user_confidence_score: Optional[float],
        is_regression: bool = False
    ) -> Dict:
        """
        Calculate the weighted trust score over the dimensions that HAVE evidence.

        M0-09 changes (see docs/00 section 8.1):
        * A dimension passed as None has no evidence. It is left out of the
          breakdown and listed in `missing_dimensions`; it is never given a
          default score (previously 70, or 100 for fairness).
        * Weights are renormalised over the dimensions with evidence, and
          `coverage` reports what share of the applicable weight that is.
        * Any dimension below the critical threshold (40) is listed in
          `blocking_dimensions` and caps the grade at "Fair": a severe
          failure in one dimension can no longer be averaged into "Good".
        """
        scores = {
            'data_quality': data_quality_score,
            'model_performance': model_performance_score,
            'explainability': explainability_score,
            'fairness': fairness_score,
            'user_confidence': user_confidence_score,
        }
        not_applicable = ['fairness'] if is_regression else []
        applicable = {k: v for k, v in scores.items() if k not in not_applicable}
        available = {k: float(v) for k, v in applicable.items() if v is not None}
        missing = [k for k, v in applicable.items() if v is None]

        applicable_weight = sum(self.weights[k] for k in applicable)
        available_weight = sum(self.weights[k] for k in available)
        coverage = available_weight / applicable_weight if applicable_weight else 0.0

        warnings: List[str] = []
        if missing:
            warnings.append(
                "No evidence for: " + ", ".join(d.replace('_', ' ') for d in missing)
                + ". These dimensions are excluded, not assumed."
            )

        if not available:
            return {
                'overall_score': None,
                'grade': 'No evidence',
                'breakdown': {},
                'coverage': 0.0,
                'missing_dimensions': missing,
                'not_applicable': not_applicable,
                'blocking_dimensions': [],
                'warnings': warnings,
                'timestamp': datetime.now().isoformat(),
                'recommendations': [self._missing_recommendation(d) for d in missing][:5],
            }

        weights = {k: self.weights[k] / available_weight for k in available}
        overall_score = sum(available[k] * weights[k] for k in available)
        overall_score = max(0.0, min(100.0, overall_score))

        breakdown = {
            k: {
                'score': available[k],
                'weight': weights[k],
                'contribution': available[k] * weights[k],
            }
            for k in available
        }

        blocking = [k for k, v in available.items() if v < self.thresholds['fair']]
        grade = self._get_grade(overall_score)
        if blocking:
            warnings.append(
                "Critical result in " + ", ".join(d.replace('_', ' ') for d in blocking)
                + ": the overall grade is capped at 'Fair' so it cannot mask this failure."
            )
            if grade in ('Excellent', 'Good'):
                grade = 'Fair'
        if coverage < 0.6:
            warnings.append(
                f"Low evidence coverage ({coverage:.0%} of the score's weight has evidence); "
                "treat the overall score as provisional."
            )

        recommendations = self._generate_recommendations(breakdown)
        recommendations += [self._missing_recommendation(d) for d in missing]
        if len(recommendations) > 1:
            recommendations = [r for r in recommendations if not r.startswith('\u2705')]

        return {
            'overall_score': round(overall_score, 2),
            'grade': grade,
            'breakdown': breakdown,
            'coverage': round(coverage, 4),
            'missing_dimensions': missing,
            'not_applicable': not_applicable,
            'blocking_dimensions': blocking,
            'warnings': warnings,
            'timestamp': datetime.now().isoformat(),
            'recommendations': recommendations[:5],
        }

    @staticmethod
    def _missing_recommendation(dimension: str) -> str:
        return {
            'data_quality': 'No data-quality evidence: run a health check on the dataset',
            'model_performance': 'No model-performance evidence: select a trained model',
            'explainability': 'No explainability evidence: the model has no stored explanations',
            'fairness': 'No fairness evidence: run a fairness analysis with a sensitive attribute',
            'user_confidence': 'No reviewer ratings yet: ask domain experts to rate the model',
        }.get(dimension, f'No evidence for {dimension}')

    def _get_grade(self, score: float) -> str:
        """Convert score to grade"""
        if score >= self.thresholds['excellent']:
            return 'Excellent'
        elif score >= self.thresholds['good']:
            return 'Good'
        elif score >= self.thresholds['fair']:
            return 'Fair'
        else:
            return 'Poor'
    
    def _generate_recommendations(self, breakdown: Dict) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []
        
        # Check each dimension
        for dimension, details in breakdown.items():
            score = details['score']
            
            if score < 60:  # Below "Good" threshold
                rec = self._get_recommendation(dimension, score)
                if rec:
                    recommendations.append(rec)
        
        # Sort by priority (lowest scores first)
        sorted_dims = sorted(breakdown.items(), key=lambda x: x[1]['score'])
        
        if not recommendations:
            recommendations.append("✅ All dimensions are performing well!")
        
        return recommendations[:5]  # Top 5 recommendations
    
    def _get_recommendation(self, dimension: str, score: float) -> Optional[str]:
        """Get specific recommendation for dimension"""
        
        recommendations_map = {
            'data_quality': {
                'critical': '🚨 URGENT: Fix critical data quality issues (missing values, outliers)',
                'moderate': '⚠️ Improve data quality by cleaning and validating data',
                'minor': '💡 Consider additional data preprocessing steps'
            },
            'model_performance': {
                'critical': '🚨 URGENT: Model performance is poor - retrain or try different models',
                'moderate': '⚠️ Model performance can be improved with hyperparameter tuning',
                'minor': '💡 Consider feature engineering to boost performance'
            },
            'explainability': {
                'critical': '🚨 URGENT: Model is not explainable - use simpler models or add explanations',
                'moderate': '⚠️ Improve model interpretability with SHAP or LIME',
                'minor': '💡 Enhance explanations with natural language descriptions'
            },
            'fairness': {
                'critical': '🚨 URGENT: Significant bias detected - address immediately',
                'moderate': '⚠️ Some fairness concerns - check for demographic disparities',
                'minor': '💡 Monitor fairness metrics regularly'
            },
            'user_confidence': {
                'critical': '🚨 URGENT: Users don\'t trust the model - gather feedback',
                'moderate': '⚠️ User confidence is low - improve communication and transparency',
                'minor': '💡 Continue gathering user feedback to improve trust'
            }
        }
        
        if score < 40:
            severity = 'critical'
        elif score < 60:
            severity = 'moderate'
        else:
            severity = 'minor'
        
        return recommendations_map.get(dimension, {}).get(severity)


class TrustMetricsCalculator:
    """
    Calculate individual trust metric scores
    """
    
    @staticmethod
    def calculate_data_quality_score(health_report: Dict) -> Tuple[float, Dict]:
        """
        Calculate data quality score from health report
        
        Returns: (score, details)
        """
        
        # Base score
        score = health_report.get('overall_score', 0)
        
        # Additional penalties
        penalties = {
            'missing_values': 0,
            'outliers': 0,
            'duplicates': 0,
            'critical_issues': 0
        }
        
        # Missing values penalty
        missing_pct = float(health_report.get('missing_values', {}).get('missing_percentage', '0').rstrip('%'))
        if missing_pct > 20:
            penalties['missing_values'] = 10
        elif missing_pct > 10:
            penalties['missing_values'] = 5
        
        # Outliers penalty
        outlier_cols = health_report.get('outliers', {}).get('columns_with_outliers', 0)
        if outlier_cols > 5:
            penalties['outliers'] = 10
        elif outlier_cols > 2:
            penalties['outliers'] = 5
        
        # Duplicates penalty
        dup_count = health_report.get('duplicates', {}).get('count', 0)
        if dup_count > 100:
            penalties['duplicates'] = 10
        elif dup_count > 10:
            penalties['duplicates'] = 5
        
        # Critical issues penalty
        critical_issues = health_report.get('critical_issues', [])
        penalties['critical_issues'] = len(critical_issues) * 5
        
        # Calculate final score
        total_penalty = sum(penalties.values())
        final_score = max(0, score - total_penalty)
        
        details = {
            'base_score': score,
            'penalties': penalties,
            'final_score': final_score
        }
        
        return final_score, details
    
    @staticmethod
    def calculate_model_performance_score(
        metrics: Dict,
        problem_type: str
    ) -> Tuple[float, Dict]:
        """
        Calculate model performance score
        
        Returns: (score, details)
        """
        
        if problem_type == 'classification':
            # Use F1 score as primary metric
            f1 = metrics.get('f1', 0)
            accuracy = metrics.get('accuracy', 0)
            
            # Convert to 0-100 scale
            score = (f1 * 0.6 + accuracy * 0.4) * 100
            
            details = {
                'primary_metric': 'f1_score',
                'f1_score': f1,
                'accuracy': accuracy,
                'precision': metrics.get('precision', 0),
                'recall': metrics.get('recall', 0)
            }
        
        else:  # regression
            # Use R2 score
            r2 = metrics.get('r2', 0)
            
            # Convert to 0-100 scale (R2 can be negative)
            score = max(0, r2 * 100)
            
            details = {
                'primary_metric': 'r2_score',
                'r2_score': r2,
                'rmse': metrics.get('rmse', 0),
                'mae': metrics.get('mae', 0)
            }
        
        # Cross-validation stability bonus
        cv_std = metrics.get('cv_std', 0)
        if cv_std < 0.05:  # Very stable
            score += 5
        elif cv_std > 0.15:  # Very unstable
            score -= 10
        
        score = max(0, min(100, score))
        
        return score, details
    
    @staticmethod
    def calculate_explainability_score(
        explanations: Dict,
        shap_history: Optional[List[Dict]] = None
    ) -> Tuple[float, Dict]:
        """
        Calculate explainability score
        
        Factors:
        1. Explanation availability (40%)
        2. Explanation consistency (30%) - UNIQUE INNOVATION
        3. Feature importance clarity (30%)
        """
        
        score = 0
        details = {}
        
        # 1. Availability (40 points)
        if 'feature_importance' in explanations:
            score += 20
            details['has_feature_importance'] = True
        
        if explanations.get('shap', {}).get('available'):
            score += 20
            details['has_shap'] = True
        
        # 2. Consistency (30 points) - UNIQUE INNOVATION
        if shap_history and len(shap_history) > 1:
            consistency_score = TrustMetricsCalculator._calculate_shap_consistency(shap_history)
            score += consistency_score * 30
            details['shap_consistency'] = consistency_score
        else:
            # No history yet, give benefit of doubt
            score += 20
            details['shap_consistency'] = None
        
        # 3. Feature importance clarity (30 points)
        if 'feature_importance' in explanations:
            importance = explanations['feature_importance']
            
            # Check if top features dominate
            if importance:
                values = list(importance.values())
                top_3_sum = sum(sorted(values, reverse=True)[:3])
                
                if top_3_sum > 0.7:  # Top 3 features explain 70%+
                    score += 30
                    details['feature_clarity'] = 'high'
                elif top_3_sum > 0.5:
                    score += 20
                    details['feature_clarity'] = 'medium'
                else:
                    score += 10
                    details['feature_clarity'] = 'low'
        
        return min(100, score), details
    
    @staticmethod
    def _calculate_shap_consistency(shap_history: List[Dict]) -> float:
        """
        UNIQUE INNOVATION: Measure explanation stability
        
        Calculates how consistent SHAP values are across predictions
        High consistency = More trustworthy explanations
        """
        
        if len(shap_history) < 2:
            return 1.0
        
        # Extract feature importance rankings from each prediction
        rankings = []
        
        for shap_dict in shap_history:
            if 'shap_values' in shap_dict:
                # Sort features by absolute SHAP value
                sorted_features = sorted(
                    shap_dict['shap_values'].items(),
                    key=lambda x: abs(x[1]),
                    reverse=True
                )
                rankings.append([f[0] for f in sorted_features[:5]])  # Top 5
        
        # Calculate Kendall's tau (rank correlation)
        if len(rankings) >= 2:
            from scipy.stats import kendalltau
            
            # Compare consecutive predictions
            correlations = []
            for i in range(len(rankings) - 1):
                # Convert to numeric ranks
                rank1 = {feat: idx for idx, feat in enumerate(rankings[i])}
                rank2 = {feat: idx for idx, feat in enumerate(rankings[i+1])}
                
                # Get common features
                common_features = set(rank1.keys()) & set(rank2.keys())
                
                if len(common_features) >= 2:
                    r1 = [rank1[f] for f in common_features]
                    r2 = [rank2[f] for f in common_features]
                    
                    tau, _ = kendalltau(r1, r2)
                    correlations.append(tau)
            
            if correlations:
                # Average correlation (0 to 1)
                avg_correlation = np.mean(correlations)
                # Convert from -1,1 to 0,1
                consistency = (avg_correlation + 1) / 2
                return consistency
        
        return 0.8  # Default if can't calculate
    
    @staticmethod
    def calculate_fairness_score(bias_report: Dict) -> Tuple[float, Dict]:
        """
        Calculate fairness score
        """
        
        score = 100  # Start perfect
        details = {}
        
        # Class imbalance penalty
        if 'class_imbalance' in bias_report:
            imbalance = bias_report['class_imbalance']
            
            if imbalance.get('is_imbalanced'):
                severity = imbalance.get('severity', 'LOW')
                
                if severity == 'HIGH':
                    score -= 30
                elif severity == 'MODERATE':
                    score -= 15
                else:
                    score -= 5
                
                details['class_imbalance'] = {
                    'severity': severity,
                    'ratio': imbalance.get('ratio', 1)
                }
        
        # Demographic parity penalty
        if 'demographic_parity' in bias_report:
            parity = bias_report['demographic_parity']
            
            if not parity.get('is_fair', True):
                disparity = parity.get('max_disparity', 0)
                
                if disparity > 0.2:  # >20% disparity
                    score -= 40
                elif disparity > 0.1:
                    score -= 20
                else:
                    score -= 10
                
                details['demographic_parity'] = {
                    'max_disparity': disparity,
                    'is_fair': False
                }
        
        score = max(0, score)
        
        return score, details
    
    @staticmethod
    def calculate_user_confidence_score(
        feedback_data: List[Dict]
    ) -> Tuple[float, Dict]:
        """
        Calculate user confidence score from feedback
        
        Feedback format:
        [
            {'prediction_id': 'xxx', 'rating': 1-5, 'timestamp': '...'},
            ...
        ]
        """
        
        if not feedback_data:
            # No feedback yet - neutral score
            return 70.0, {'status': 'no_feedback', 'count': 0}
        
        # Calculate average rating
        ratings = [f['rating'] for f in feedback_data if 'rating' in f]
        
        if not ratings:
            return 70.0, {'status': 'no_ratings', 'count': 0}
        
        avg_rating = np.mean(ratings)
        
        # Convert 1-5 scale to 0-100
        score = (avg_rating - 1) / 4 * 100
        
        # Confidence based on sample size
        confidence_multiplier = min(1.0, len(ratings) / 50)  # Full confidence at 50+ ratings
        
        # Apply confidence
        final_score = score * confidence_multiplier + 70 * (1 - confidence_multiplier)
        
        details = {
            'average_rating': avg_rating,
            'rating_count': len(ratings),
            'confidence_level': confidence_multiplier,
            'recent_trend': 'improving' if len(ratings) > 5 and np.mean(ratings[-5:]) > avg_rating else 'stable'
        }
        
        return final_score, details