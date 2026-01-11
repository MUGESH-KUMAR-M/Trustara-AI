"""
Unit tests for bias detection
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from src.preprocessing.bias_detector import BiasDetector


@pytest.fixture
def imbalanced_data():
    """Create imbalanced dataset"""
    return pd.DataFrame({
        'target': [0] * 90 + [1] * 10
    })


@pytest.fixture
def balanced_data():
    """Create balanced dataset"""
    return pd.DataFrame({
        'target': [0] * 50 + [1] * 50
    })


class TestBiasDetector:
    """Test suite for BiasDetector"""
    
    def test_initialization(self):
        """Test detector initialization"""
        detector = BiasDetector()
        assert detector.bias_report == {}
    
    def test_class_imbalance_detection_imbalanced(self, imbalanced_data):
        """Test detection of class imbalance"""
        detector = BiasDetector()
        result = detector.check_class_imbalance(imbalanced_data, 'target')
        
        assert result['is_imbalanced'] == True
        assert result['ratio'] > 3
        assert result['severity'] in ['HIGH', 'MODERATE']
    
    def test_class_imbalance_detection_balanced(self, balanced_data):
        """Test with balanced data"""
        detector = BiasDetector()
        result = detector.check_class_imbalance(balanced_data, 'target')
        
        assert result['is_imbalanced'] == False
        assert result['severity'] == 'LOW'
    
    def test_demographic_parity(self):
        """Test demographic parity check"""
        predictions = np.array([1, 1, 0, 0, 1, 1, 0, 0])
        sensitive_attr = np.array([0, 0, 0, 0, 1, 1, 1, 1])
        
        detector = BiasDetector()
        result = detector.check_demographic_parity(predictions, sensitive_attr)
        
        assert 'positive_rates' in result
        assert 'max_disparity' in result
        assert 'is_fair' in result
    
    def test_demographic_parity_unfair(self):
        """Test with unfair predictions"""
        # Group 0: 80% positive, Group 1: 20% positive
        predictions = np.array([1, 1, 1, 1, 0, 0, 0, 1])
        sensitive_attr = np.array([0, 0, 0, 0, 1, 1, 1, 1])
        
        detector = BiasDetector()
        result = detector.check_demographic_parity(predictions, sensitive_attr)
        
        assert result['is_fair'] == False
        assert result['max_disparity'] > 0.1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])