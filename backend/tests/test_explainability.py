"""
Unit tests for explainable model builder
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from src.core.explainable_model_builder import ExplainableModelBuilder


@pytest.fixture
def classification_data():
    """Create sample classification dataset"""
    np.random.seed(42)
    
    X = pd.DataFrame({
        'feature1': np.random.randn(200),
        'feature2': np.random.randn(200),
        'feature3': np.random.randn(200)
    })
    
    # Create target based on features
    y = pd.Series((X['feature1'] + X['feature2'] > 0).astype(int))
    
    return X, y


@pytest.fixture
def regression_data():
    """Create sample regression dataset"""
    np.random.seed(42)
    
    X = pd.DataFrame({
        'feature1': np.random.randn(200),
        'feature2': np.random.randn(200),
        'feature3': np.random.randn(200)
    })
    
    # Create continuous target
    y = pd.Series(X['feature1'] * 2 + X['feature2'] * 3 + np.random.randn(200) * 0.5)
    
    return X, y


class TestModelBuilder:
    """Test suite for ExplainableModelBuilder"""
    
    def test_initialization(self):
        """Test builder initialization"""
        builder = ExplainableModelBuilder()
        assert builder.model is None
        assert builder.model_type is None
        assert builder.problem_type is None
    
    def test_classification_detection(self, classification_data):
        """Test automatic classification problem detection"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        problem_type = builder._detect_problem_type(y)
        
        assert problem_type == 'classification'
    
    def test_regression_detection(self, regression_data):
        """Test automatic regression problem detection"""
        X, y = regression_data
        
        builder = ExplainableModelBuilder()
        problem_type = builder._detect_problem_type(y)
        
        assert problem_type == 'regression'
    
    def test_classification_training(self, classification_data):
        """Test classification model training"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y, test_size=0.2)
        
        # Check results structure
        assert 'model' in results
        assert 'model_type' in results
        assert 'problem_type' in results
        assert 'performance' in results
        assert 'explanations' in results
        
        # Check problem type
        assert results['problem_type'] == 'classification'
        
        # Check performance metrics exist
        assert 'accuracy' in results['performance']
        assert 'precision' in results['performance']
        assert 'recall' in results['performance']
        assert 'f1' in results['performance']
    
    def test_regression_training(self, regression_data):
        """Test regression model training"""
        X, y = regression_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y, test_size=0.2)
        
        # Check results structure
        assert results['problem_type'] == 'regression'
        
        # Check performance metrics
        assert 'r2' in results['performance']
        assert 'rmse' in results['performance']
        assert 'mae' in results['performance']
    
    def test_feature_importance_extraction(self, classification_data):
        """Test feature importance extraction"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y)
        
        # Check feature importance exists
        assert 'feature_importance' in results['explanations']
        
        importance = results['explanations']['feature_importance']
        
        # Should have importance for all features
        assert len(importance) == len(X.columns)
        
        # All importances should be non-negative
        assert all(v >= 0 for v in importance.values())
    
    def test_model_card_generation(self, classification_data):
        """Test model card generation"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y)
        
        # Check model card exists
        assert 'model_card' in results
        
        model_card = results['model_card']
        
        # Check required sections
        assert 'model_details' in model_card
        assert 'intended_use' in model_card
        assert 'performance' in model_card
        assert 'limitations' in model_card
        assert 'recommendations' in model_card
    
    def test_multiple_model_comparison(self, classification_data):
        """Test that multiple models are trained and compared"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y)
        
        # Check that multiple models were trained
        assert 'all_models' in results
        assert len(results['all_models']) > 1
    
    def test_model_preference_interpretable(self, classification_data):
        """Test interpretable model preference"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y, model_preference='interpretable')
        
        # Should prefer simpler models
        assert results['model_type'] in ['Logistic Regression', 'Decision Tree']
    
    def test_prediction_explanation(self, classification_data):
        """Test single prediction explanation"""
        X, y = classification_data
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y)
        
        # Make prediction on new data
        X_new = X.iloc[[0]]
        explanation = builder.explain_prediction(X_new)
        
        # Check explanation structure
        assert 'prediction' in explanation
        assert 'feature_contributions' in explanation
        assert 'natural_language' in explanation


class TestDataPreprocessing:
    """Test data preprocessing in model builder"""
    
    def test_categorical_encoding(self):
        """Test automatic categorical encoding"""
        X = pd.DataFrame({
            'numeric': [1, 2, 3, 4, 5],
            'categorical': ['A', 'B', 'C', 'A', 'B']
        })
        y = pd.Series([0, 1, 0, 1, 0])
        
        builder = ExplainableModelBuilder()
        X_processed, y_processed = builder._preprocess_data(X, y)
        
        # Check all columns are numeric
        assert X_processed.shape[1] == 2
        assert not np.isnan(X_processed).any()
    
    def test_scaling(self):
        """Test feature scaling"""
        X = pd.DataFrame({
            'large_scale': [1000, 2000, 3000],
            'small_scale': [0.1, 0.2, 0.3]
        })
        y = pd.Series([0, 1, 0])
        
        builder = ExplainableModelBuilder()
        X_processed, y_processed = builder._preprocess_data(X, y)
        
        # Check that scaling was applied (mean near 0, std near 1)
        assert abs(X_processed.mean()) < 1
        assert abs(X_processed.std() - 1) < 1


class TestEdgeCases:
    """Test edge cases"""
    
    def test_small_dataset(self):
        """Test with very small dataset"""
        X = pd.DataFrame({
            'f1': [1, 2, 3],
            'f2': [4, 5, 6]
        })
        y = pd.Series([0, 1, 0])
        
        builder = ExplainableModelBuilder()
        
        # Should handle gracefully or raise informative error
        try:
            results = builder.auto_build(X, y, test_size=0.3)
            assert results is not None
        except ValueError as e:
            # Acceptable if it requires more data
            assert "data" in str(e).lower()
    
    def test_perfect_separation(self):
        """Test with perfectly separable data"""
        X = pd.DataFrame({
            'f1': [1, 2, 3, 4, 5],
            'f2': [5, 4, 3, 2, 1]
        })
        y = pd.Series([0, 0, 0, 1, 1])
        
        builder = ExplainableModelBuilder()
        results = builder.auto_build(X, y)
        
        # Should achieve very high performance
        assert results['performance']['accuracy'] > 0.8


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

class TestNoLeakage:
    """M0-08: preprocessing must be fitted on the training split only."""

    def test_scaler_fitted_on_training_rows_only(self, classification_data):
        X, y = classification_data
        builder = ExplainableModelBuilder()
        builder.auto_build(X, y, test_size=0.25)
        # 200 rows, 25% held out -> the scaler must have seen exactly 150 rows
        assert builder.scaler.n_samples_seen_ == 150

    def test_test_only_extreme_value_does_not_shift_training_stats(self):
        rng = np.random.RandomState(0)
        X = pd.DataFrame({'f': rng.randn(100), 'g': rng.randn(100)})
        y = pd.Series((X['f'] > 0).astype(int))
        builder = ExplainableModelBuilder()
        builder.auto_build(X, y, test_size=0.2)
        train_idx_mean = builder.scaler.mean_[0]
        # Transforming a scoring batch that contains an absurd outlier must
        # never change the statistics fitted on the training split.
        batch = X.iloc[:5].copy()
        batch.loc[batch.index[0], 'f'] = 1e9
        builder.transform(batch)
        assert builder.scaler.mean_[0] == train_idx_mean
        assert abs(train_idx_mean) < 1  # not contaminated by any 1e9 value


class TestTransformFallbacks:
    """Unseen or missing categories are handled per value, not per column."""

    def test_unseen_category_only_affects_that_row(self):
        X = pd.DataFrame({
            'num': np.arange(40, dtype=float),
            'cat': ['A', 'B', 'A', 'A'] * 10,
        })
        y = pd.Series([0, 1] * 20)
        builder = ExplainableModelBuilder()
        builder.problem_type = 'classification'
        builder._preprocess_data(X, y)

        new = pd.DataFrame({'num': [1.0, 2.0, 3.0], 'cat': ['B', 'Z', None]})
        out = builder.transform(new)
        le = builder.label_encoders['cat']
        encoded = builder.scaler.inverse_transform(out)[:, 1].round().astype(int)
        # 'B' keeps its own code; unseen 'Z' and missing both map to the mode 'A'
        assert list(le.inverse_transform(encoded)) == ['B', 'A', 'A']

    def test_unseen_target_class_never_counts_as_correct(self):
        builder = ExplainableModelBuilder()
        builder.problem_type = 'classification'
        X = pd.DataFrame({'f': [1.0, 2.0, 3.0, 4.0]})
        builder._preprocess_data(X, pd.Series(['yes', 'no', 'yes', 'no']))
        encoded = builder.transform_target(pd.Series(['yes', 'maybe']))
        assert encoded[0] in (0, 1) and encoded[1] == -1
