"""
Continuous Trust Monitoring System
Real-time trust score calculation and tracking
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta
import json
from pathlib import Path

from .trust_calculator import TrustCalculator, TrustMetricsCalculator
from ..utils.serialization import to_json_serializable


class ContinuousTrustMonitor:
    """
    Main trust monitoring system
    
    Responsibilities:
    1. Collect metrics from all sources
    2. Calculate trust scores
    3. Track history
    4. Detect trust degradation
    5. Generate alerts
    """
    
    def __init__(self, project_id: str, storage_dir: str = 'outputs/trust_logs'):
        self.project_id = project_id
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        self.calculator = TrustCalculator()
        self.metrics_calculator = TrustMetricsCalculator()
        
        self.history: List[Dict] = []
        self.alerts: List[Dict] = []
        self.shap_history: List[Dict] = []
        
        self._load_history()
    
    def calculate_current_trust(
        self,
        health_report: Optional[Dict] = None,
        model_metrics: Optional[Dict] = None,
        model_problem_type: Optional[str] = None,
        explanations: Optional[Dict] = None,
        bias_report: Optional[Dict] = None,
        user_feedback: Optional[List[Dict]] = None
    ) -> Dict:
        """
        Calculate current trust score from all available inputs
        
        Returns complete trust report
        """
        
        # Calculate individual dimension scores
        data_quality_score = 70.0  # Default
        data_quality_details = {}
        
        if health_report:
            data_quality_score, data_quality_details = \
                self.metrics_calculator.calculate_data_quality_score(health_report)
        
        model_performance_score = 70.0  # Default
        model_performance_details = {}
        
        if model_metrics and model_problem_type:
            model_performance_score, model_performance_details = \
                self.metrics_calculator.calculate_model_performance_score(
                    model_metrics, model_problem_type
                )
        
        explainability_score = 70.0  # Default
        explainability_details = {}
        
        if explanations:
            explainability_score, explainability_details = \
                self.metrics_calculator.calculate_explainability_score(
                    explanations, self.shap_history
                )
        
        fairness_score = 100.0  # Default (assume fair)
        fairness_details = {}
        
        if bias_report:
            fairness_score, fairness_details = \
                self.metrics_calculator.calculate_fairness_score(bias_report)
        
        user_confidence_score = 70.0  # Default
        user_confidence_details = {}
        
        if user_feedback:
            user_confidence_score, user_confidence_details = \
                self.metrics_calculator.calculate_user_confidence_score(user_feedback)
        
        # Calculate overall trust score
        trust_result = self.calculator.calculate_overall_score(
            data_quality_score,
            model_performance_score,
            explainability_score,
            fairness_score,
            user_confidence_score
        )
        
        # Add detailed breakdowns
        trust_result['detailed_breakdown'] = {
            'data_quality': data_quality_details,
            'model_performance': model_performance_details,
            'explainability': explainability_details,
            'fairness': fairness_details,
            'user_confidence': user_confidence_details
        }
        
        # Store in history
        self._add_to_history(trust_result)
        
        # Check for alerts
        self._check_for_alerts(trust_result)
        
        return to_json_serializable(trust_result)
    
    def add_shap_values(self, prediction_id: str, shap_values: Dict):
        """
        Add SHAP values to history for consistency tracking
        """
        self.shap_history.append({
            'prediction_id': prediction_id,
            'timestamp': datetime.now().isoformat(),
            'shap_values': shap_values
        })
        
        # Keep last 100 predictions
        if len(self.shap_history) > 100:
            self.shap_history = self.shap_history[-100:]
        
        self._save_history()
    
    def get_trust_trend(self, days: int = 7) -> Dict:
        """
        Get trust score trend over time
        """
        
        cutoff_date = datetime.now() - timedelta(days=days)
        
        recent_history = [
            h for h in self.history
            if datetime.fromisoformat(h['timestamp']) > cutoff_date
        ]
        
        if not recent_history:
            return {
                'trend': 'no_data',
                'average_score': None,
                'min_score': None,
                'max_score': None,
                'data_points': 0
            }
        
        scores = [h['overall_score'] for h in recent_history]
        
        # Calculate trend
        if len(scores) > 1:
            # Simple linear regression
            x = list(range(len(scores)))
            slope = (scores[-1] - scores[0]) / len(scores)
            
            if slope > 2:
                trend = 'improving'
            elif slope < -2:
                trend = 'declining'
            else:
                trend = 'stable'
        else:
            trend = 'insufficient_data'
        
        return {
            'trend': trend,
            'average_score': sum(scores) / len(scores),
            'min_score': min(scores),
            'max_score': max(scores),
            'current_score': scores[-1] if scores else None,
            'data_points': len(scores),
            'history': recent_history
        }
    
    def get_alerts(self, unread_only: bool = False) -> List[Dict]:
        """
        Get trust alerts
        """
        if unread_only:
            return [a for a in self.alerts if not a.get('read', False)]
        return self.alerts
    
    def mark_alert_read(self, alert_id: str):
        """
        Mark alert as read
        """
        for alert in self.alerts:
            if alert.get('id') == alert_id:
                alert['read'] = True
        self._save_history()
    
    def _add_to_history(self, trust_result: Dict):
        """
        Add trust score to history
        """
        self.history.append(trust_result)
        
        # Keep last 1000 entries
        if len(self.history) > 1000:
            self.history = self.history[-1000:]
        
        self._save_history()
    
    def _check_for_alerts(self, trust_result: Dict):
        """
        Check if alerts should be generated
        """
        score = trust_result['overall_score']
        
        # Alert if score drops below 60
        if score < 60:
            if not any(a.get('type') == 'low_trust' and not a.get('read') for a in self.alerts):
                self.alerts.append({
                    'id': f"alert_{datetime.now().timestamp()}",
                    'type': 'low_trust',
                    'severity': 'high' if score < 40 else 'medium',
                    'message': f'Trust score has dropped to {score:.1f}',
                    'timestamp': datetime.now().isoformat(),
                    'read': False,
                    'recommendations': trust_result['recommendations']
                })
        
        # Alert if score drops significantly (>15 points)
        if len(self.history) > 1:
            prev_score = self.history[-2]['overall_score']
            if score < prev_score - 15:
                self.alerts.append({
                    'id': f"alert_{datetime.now().timestamp()}",
                    'type': 'trust_drop',
                    'severity': 'high',
                    'message': f'Trust score dropped {prev_score - score:.1f} points',
                    'timestamp': datetime.now().isoformat(),
                    'read': False,
                    'previous_score': prev_score,
                    'current_score': score
                })
        
        # Keep last 50 alerts
        if len(self.alerts) > 50:
            self.alerts = self.alerts[-50:]
        
        self._save_history()
    
    def _save_history(self):
        """
        Save history to disk
        """
        filepath = self.storage_dir / f"{self.project_id}_trust_history.json"
        
        data = {
            'history': self.history,
            'alerts': self.alerts,
            'shap_history': self.shap_history
        }
        
        with open(filepath, 'w') as f:
            json.dump(to_json_serializable(data), f, indent=2)
    
    def _load_history(self):
        """
        Load history from disk
        """
        filepath = self.storage_dir / f"{self.project_id}_trust_history.json"
        
        if filepath.exists():
            with open(filepath, 'r') as f:
                data = json.load(f)
                self.history = data.get('history', [])
                self.alerts = data.get('alerts', [])
                self.shap_history = data.get('shap_history', [])