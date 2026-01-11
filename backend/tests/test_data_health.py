"""
Unit tests for data health checker
"""

import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

from src.core.data_health_checker import DataHealthChecker


@pytest.fixture
def sample_dataframe():
    """Create sample dataframe for testing"""
    np.random.seed(42)
    
    df = pd.DataFrame({
        'id': range(100),
        'age': np.random.randint(18, 80, 100),
        'income': np.random.normal(50000, 15000, 100),
        'category': np.random.choice(['A', 'B', 'C'], 100),
        'score': np.random.uniform(0, 100, 100)
    })
    
    # Introduce issues
    df.loc[10:20, 'age'] = np.nan  # Missing values
    df.loc[5, 'income'] = 500000  # Outlier
    df = pd.concat([df, df.iloc[[0, 1, 2]]], ignore_index=True)  # Duplicates
    
    return df


class TestDataHealthChecker:
    """Test suite for DataHealthChecker"""
    
    def test_initialization(self):
        """Test checker initialization"""
        checker = DataHealthChecker()
        assert checker.health_report == {}
        assert checker.issues_detected == []
        assert checker.auto_fixes_applied == []
    
    def test_analyze_full_health(self, sample_dataframe):
        """Test full health analysis"""
        checker = DataHealthChecker()
        report = checker.analyze_full_health(sample_dataframe)
        
        # Check report structure
        assert 'overall_score' in report
        assert 'schema' in report
        assert 'missing_values' in report
        assert 'duplicates' in report
        assert 'outliers' in report
        
        # Check score is within range
        assert 0 <= report['overall_score'] <= 100
    
    def test_missing_value_detection(self, sample_dataframe):
        """Test missing value detection"""
        checker = DataHealthChecker()
        report = checker.analyze_full_health(sample_dataframe)
        
        missing_info = report['missing_values']
        
        # Should detect missing values in 'age' column
        assert missing_info['total_missing'] > 0
        assert missing_info['columns_with_missing'] > 0
    
    def test_outlier_detection(self, sample_dataframe):
        """Test outlier detection"""
        checker = DataHealthChecker()
        report = checker.analyze_full_health(sample_dataframe)
        
        outliers = report['outliers']
        
        # Should detect outlier in 'income' column
        assert outliers['columns_with_outliers'] > 0
        assert 'income' in outliers['details']
    
    def test_duplicate_detection(self, sample_dataframe):
        """Test duplicate detection"""
        checker = DataHealthChecker()
        report = checker.analyze_full_health(sample_dataframe)
        
        duplicates = report['duplicates']
        
        # Should detect 3 duplicate rows
        assert duplicates['has_duplicates'] == True
        assert duplicates['count'] == 3
    
    def test_auto_clean_conservative(self, sample_dataframe):
        """Test conservative cleaning"""
        checker = DataHealthChecker()
        checker.analyze_full_health(sample_dataframe)
        
        cleaned_df = checker.auto_clean(sample_dataframe, aggressive=False)
        
        # Check duplicates removed
        assert len(cleaned_df) < len(sample_dataframe)
        
        # Check no missing values remain
        assert cleaned_df.isnull().sum().sum() == 0
    
    def test_auto_clean_aggressive(self, sample_dataframe):
        """Test aggressive cleaning"""
        checker = DataHealthChecker()
        checker.analyze_full_health(sample_dataframe)
        
        cleaned_df = checker.auto_clean(sample_dataframe, aggressive=True)
        
        # Should remove duplicates and handle outliers
        assert len(cleaned_df) < len(sample_dataframe)
        assert cleaned_df.isnull().sum().sum() == 0
    
    def test_health_score_calculation(self):
        """Test health score calculation with different data quality"""
        checker = DataHealthChecker()
        
        # Perfect data
        perfect_df = pd.DataFrame({
            'a': range(100),
            'b': range(100),
            'c': range(100)
        })
        
        perfect_report = checker.analyze_full_health(perfect_df)
        perfect_score = perfect_report['overall_score']
        
        # Bad data
        bad_df = perfect_df.copy()
        bad_df.iloc[0:50, 0] = np.nan  # 50% missing
        bad_df = pd.concat([bad_df, bad_df], ignore_index=True)  # 50% duplicates
        
        checker2 = DataHealthChecker()
        bad_report = checker2.analyze_full_health(bad_df)
        bad_score = bad_report['overall_score']
        
        # Perfect data should score higher
        assert perfect_score > bad_score
        assert perfect_score >= 90
        assert bad_score < 70


class TestDataTypes:
    """Test handling of different data types"""
    
    def test_numeric_data(self):
        """Test with only numeric data"""
        df = pd.DataFrame({
            'int_col': [1, 2, 3, 4, 5],
            'float_col': [1.1, 2.2, 3.3, 4.4, 5.5]
        })
        
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        assert report['overall_score'] > 0
    
    def test_categorical_data(self):
        """Test with categorical data"""
        df = pd.DataFrame({
            'cat1': ['A', 'B', 'C', 'A', 'B'],
            'cat2': ['X', 'Y', 'Z', 'X', 'Y']
        })
        
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        assert report['overall_score'] > 0
    
    def test_mixed_data(self):
        """Test with mixed data types"""
        df = pd.DataFrame({
            'numeric': [1, 2, 3, 4, 5],
            'categorical': ['A', 'B', 'C', 'A', 'B'],
            'date': pd.date_range('2020-01-01', periods=5)
        })
        
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        assert report['overall_score'] > 0


class TestEdgeCases:
    """Test edge cases and error handling"""
    
    def test_empty_dataframe(self):
        """Test with empty dataframe"""
        df = pd.DataFrame()
        
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        assert report['overall_score'] == 0
    
    def test_single_column(self):
        """Test with single column"""
        df = pd.DataFrame({'col': [1, 2, 3, 4, 5]})
        
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        assert report['overall_score'] > 0
    
    def test_all_missing(self):
        """Test with all missing values"""
        df = pd.DataFrame({
            'col1': [np.nan] * 10,
            'col2': [np.nan] * 10
        })
        
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        # Should detect severe issues
        assert report['overall_score'] < 50
        assert len(report['critical_issues']) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])