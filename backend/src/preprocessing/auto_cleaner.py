"""
Automated data cleaning strategies
"""

import pandas as pd
import numpy as np
from sklearn.impute import SimpleImputer, KNNImputer
from src.utils.repair_learner import RepairLearner


class AutoCleaner:
    """
    Intelligent automatic data cleaning
    """
    
    def __init__(self):
        self.cleaning_log = []
        self.learner = RepairLearner()
    
    def clean_missing_values(
        self,
        df: pd.DataFrame,
        strategy: str = 'auto'
    ) -> pd.DataFrame:
        """
        Handle missing values intelligently
        """
        df_cleaned = df.copy()
        
        for col in df_cleaned.columns:
            missing_pct = df_cleaned[col].isnull().mean()
            
            if missing_pct == 0:
                continue
            
            if missing_pct > 0.5:
                # Drop column if >50% missing
                df_cleaned.drop(columns=[col], inplace=True)
                self.cleaning_log.append(f"Dropped {col} (>{missing_pct:.0%} missing)")
            
            elif df_cleaned[col].dtype in ['int64', 'float64']:
                # Numeric: use median
                df_cleaned[col].fillna(df_cleaned[col].median(), inplace=True)
                self.cleaning_log.append(f"Imputed {col} with median")
            
            else:
                # Categorical: use mode
                # Check for learned preference
                learned_action = self.learner.get_recommendation('missing_categorical', col)
                if learned_action == 'drop':
                    df_cleaned.drop(columns=[col], inplace=True)
                    self.cleaning_log.append(f"Dropped {col} (Learned preference)")
                else:
                    df_cleaned[col].fillna(df_cleaned[col].mode()[0], inplace=True)
                    self.cleaning_log.append(f"Imputed {col} with mode")
                    # Self-reinforce/log this automated action
                    self.learner.learn_from_action('missing_categorical', col, 'impute_mode', {'auto': True})
        
        return df_cleaned
    
    def remove_outliers(
        self,
        df: pd.DataFrame,
        method: str = 'iqr',
        threshold: float = 3.0
    ) -> pd.DataFrame:
        """
        Remove or cap outliers
        """
        df_cleaned = df.copy()
        
        numeric_cols = df_cleaned.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            if method == 'iqr':
                Q1 = df_cleaned[col].quantile(0.25)
                Q3 = df_cleaned[col].quantile(0.75)
                IQR = Q3 - Q1
                
                lower = Q1 - threshold * IQR
                upper = Q3 + threshold * IQR
                
                df_cleaned[col] = df_cleaned[col].clip(lower=lower, upper=upper)
        
        return df_cleaned