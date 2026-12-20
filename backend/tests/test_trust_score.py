import pytest
from trustara_engine.trust.score import TrustCalculator, TrustMetricsCalculator


def test_trust_calculator_basic():
    """Test basic trust score calculation"""
    calculator = TrustCalculator()
    
    result = calculator.calculate_overall_score(
        data_quality_score=80,
        model_performance_score=85,
        explainability_score=75,
        fairness_score=90,
        user_confidence_score=70
    )
    
    assert 'overall_score' in result
    assert 0 <= result['overall_score'] <= 100
    assert result['grade'] in ['Excellent', 'Good', 'Fair', 'Poor']


def test_data_quality_score():
    """Test data quality score calculation"""
    metrics_calc = TrustMetricsCalculator()
    
    health_report = {
        'overall_score': 75,
        'missing_values': {'missing_percentage': '5%'},
        'outliers': {'columns_with_outliers': 2},
        'duplicates': {'count': 5},
        'critical_issues': []
    }
    
    score, details = metrics_calc.calculate_data_quality_score(health_report)
    
    assert 0 <= score <= 100
    assert 'base_score' in details
    assert 'penalties' in details


def test_explainability_consistency():
    """Test SHAP consistency calculation"""
    shap_history = [
        {'shap_values': {'age': 0.3, 'income': 0.5, 'score': 0.2}},
        {'shap_values': {'age': 0.35, 'income': 0.45, 'score': 0.2}},
        {'shap_values': {'age': 0.32, 'income': 0.48, 'score': 0.2}}
    ]
    
    consistency = TrustMetricsCalculator._calculate_shap_consistency(shap_history)
    
    assert 0 <= consistency <= 1
    assert consistency > 0.5  # Should be relatively consistent


if __name__ == "__main__":
    pytest.main([__file__, "-v"])