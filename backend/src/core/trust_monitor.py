"""
Continuous Trust Monitoring System
Real-time trust score calculation and tracking with Redis
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import redis.asyncio as redis

from .trust_calculator import TrustCalculator, TrustMetricsCalculator
from ..utils.serialization import to_json_serializable

# Redis Configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

class ContinuousTrustMonitor:
    """
    Main trust monitoring system backed by Redis
    
    Responsibilities:
    1. Collect metrics from all sources
    2. Calculate trust scores
    3. Track history persistently in Redis
    4. Detect trust degradation
    5. Generate alerts
    """
    
    def __init__(self, project_id: str, storage_dir: str = 'outputs/trust_logs'):
        self.project_id = project_id
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        self.calculator = TrustCalculator()
        self.metrics_calculator = TrustMetricsCalculator()
        
        # Keys for Redis
        self.redis_history_key = f"trust_history:{self.project_id}"
        self.redis_alerts_key = f"trust_alerts:{self.project_id}"
        self.redis_shap_key = f"trust_shap:{self.project_id}"
        
    async def _add_to_history(self, trust_result: Dict):
        """Append to Redis list"""
        await redis_client.rpush(self.redis_history_key, json.dumps(trust_result))
        # Keep last 1000 items
        await redis_client.ltrim(self.redis_history_key, -1000, -1)

    async def _get_history(self) -> List[Dict]:
        """Fetch history from Redis"""
        items = await redis_client.lrange(self.redis_history_key, 0, -1)
        return [json.loads(item) for item in items]
        
    async def _check_for_alerts(self, trust_result: Dict):
        score = trust_result.get('overall_score', 0)
        if score < 70:
            alert = {
                'id': f"alert_{datetime.now().timestamp()}",
                'timestamp': datetime.now().isoformat(),
                'type': 'trust_degradation',
                'message': f"Trust score degraded to {score}",
                'read': False
            }
            await redis_client.rpush(self.redis_alerts_key, json.dumps(alert))
            await redis_client.ltrim(self.redis_alerts_key, -100, -1)
    
    async def calculate_current_trust(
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
        """
        # Calculate individual dimension scores
        data_quality_score, data_quality_details = (70.0, {})
        if health_report:
            data_quality_score, data_quality_details = \
                self.metrics_calculator.calculate_data_quality_score(health_report)
        
        model_performance_score, model_performance_details = (70.0, {})
        if model_metrics and model_problem_type:
            model_performance_score, model_performance_details = \
                self.metrics_calculator.calculate_model_performance_score(
                    model_metrics, model_problem_type
                )
        
        shap_history = await self.get_shap_history()
        explainability_score, explainability_details = (70.0, {})
        if explanations:
            explainability_score, explainability_details = \
                self.metrics_calculator.calculate_explainability_score(
                    explanations, shap_history
                )
        
        fairness_score, fairness_details = (100.0, {})
        if bias_report:
            fairness_score, fairness_details = \
                self.metrics_calculator.calculate_fairness_score(bias_report)
        
        user_confidence_score, user_confidence_details = (70.0, {})
        if user_feedback:
            user_confidence_score, user_confidence_details = \
                self.metrics_calculator.calculate_user_confidence_score(user_feedback)
        
        is_regression = (model_problem_type == 'regression' or model_problem_type == 'REGRESSION')

        trust_result = self.calculator.calculate_overall_score(
            data_quality_score, model_performance_score, explainability_score,
            fairness_score, user_confidence_score, is_regression=is_regression
        )
        
        trust_result['detailed_breakdown'] = {
            'data_quality': data_quality_details,
            'model_performance': model_performance_details,
            'explainability': explainability_details,
            'fairness': fairness_details,
            'user_confidence': user_confidence_details
        }
        
        await self._add_to_history(trust_result)
        await self._check_for_alerts(trust_result)
        
        return to_json_serializable(trust_result)
    
    async def add_shap_values(self, prediction_id: str, shap_values: Dict):
        """Add SHAP values to Redis history"""
        entry = {
            'prediction_id': prediction_id,
            'timestamp': datetime.now().isoformat(),
            'shap_values': shap_values
        }
        await redis_client.rpush(self.redis_shap_key, json.dumps(entry))
        await redis_client.ltrim(self.redis_shap_key, -100, -1)

    async def get_shap_history(self) -> List[Dict]:
        items = await redis_client.lrange(self.redis_shap_key, 0, -1)
        return [json.loads(item) for item in items]
    
    async def get_trust_trend(self, days: int = 7) -> Dict:
        cutoff_date = datetime.now() - timedelta(days=days)
        history = await self._get_history()
        
        recent_history = [
            h for h in history
            if datetime.fromisoformat(h['timestamp']) > cutoff_date
        ]
        
        if not recent_history:
            return {
                'trend': 'no_data', 'average_score': None, 'min_score': None,
                'max_score': None, 'data_points': 0
            }
        
        scores = [h['overall_score'] for h in recent_history]
        
        if len(scores) > 1:
            slope = (scores[-1] - scores[0]) / len(scores)
            if slope > 2: trend = 'improving'
            elif slope < -2: trend = 'declining'
            else: trend = 'stable'
        else:
            trend = 'insufficient_data'
        
        return {
            'trend': trend, 'average_score': sum(scores) / len(scores),
            'min_score': min(scores), 'max_score': max(scores),
            'current_score': scores[-1] if scores else None, 'data_points': len(scores),
            'history': recent_history
        }
    
    async def get_alerts(self, unread_only: bool = False) -> List[Dict]:
        items = await redis_client.lrange(self.redis_alerts_key, 0, -1)
        alerts = [json.loads(item) for item in items]
        if unread_only:
            return [a for a in alerts if not a.get('read', False)]
        return alerts
    
    async def mark_alert_read(self, alert_id: str):
        items = await redis_client.lrange(self.redis_alerts_key, 0, -1)
        for i, item in enumerate(items):
            alert = json.loads(item)
            if alert.get('id') == alert_id:
                alert['read'] = True
                await redis_client.lset(self.redis_alerts_key, i, json.dumps(alert))
                break