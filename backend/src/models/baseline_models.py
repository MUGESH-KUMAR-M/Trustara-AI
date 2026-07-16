"""
Collection of baseline models for comparison
"""

from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.naive_bayes import GaussianNB
import numpy as np
import random

SEED = 42
random.seed(SEED)
np.random.seed(SEED)


class BaselineModels:
    """
    Provides baseline model implementations
    """
    
    @staticmethod
    def get_classifier(model_type: str):
        """Get classification model"""
        models = {
            'logistic': LogisticRegression(max_iter=1000, random_state=SEED),
            'decision_tree': DecisionTreeClassifier(max_depth=5, random_state=SEED),
            'random_forest': RandomForestClassifier(n_estimators=100, random_state=SEED),
            'LightGBM': LGBMClassifier(n_estimators=100, random_state=SEED, n_jobs=1, deterministic=True, force_row_wise=True),
            'XGBoost': XGBClassifier(n_estimators=100, random_state=SEED, eval_metric='logloss', n_jobs=1),
            'naive_bayes': GaussianNB()
        }
        return models.get(model_type)
    
    @staticmethod
    def get_regressor(model_type: str):
        """Get regression model"""
        models = {
            'linear': LinearRegression(),
            'decision_tree': DecisionTreeRegressor(max_depth=5, random_state=SEED),
            'random_forest': RandomForestRegressor(n_estimators=100, random_state=SEED),
            'LightGBM': LGBMRegressor(n_estimators=100, random_state=SEED, n_jobs=1, deterministic=True, force_row_wise=True),
            'XGBoost': XGBRegressor(n_estimators=100, random_state=SEED, n_jobs=1)
        }
        return models.get(model_type)