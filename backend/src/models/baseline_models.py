"""
Collection of baseline models for comparison
"""

from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.naive_bayes import GaussianNB


class BaselineModels:
    """
    Provides baseline model implementations
    """
    
    @staticmethod
    def get_classifier(model_type: str):
        """Get classification model"""
        models = {
            'logistic': LogisticRegression(max_iter=1000),
            'decision_tree': DecisionTreeClassifier(max_depth=5),
            'random_forest': RandomForestClassifier(n_estimators=100),
            'naive_bayes': GaussianNB()
        }
        return models.get(model_type)
    
    @staticmethod
    def get_regressor(model_type: str):
        """Get regression model"""
        models = {
            'linear': LinearRegression(),
            'decision_tree': DecisionTreeRegressor(max_depth=5),
            'random_forest': RandomForestRegressor(n_estimators=100)
        }
        return models.get(model_type)