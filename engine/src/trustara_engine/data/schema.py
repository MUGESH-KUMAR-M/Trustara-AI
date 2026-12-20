"""
Validate data schema and types
"""

import pandas as pd
from typing import Dict, List


class SchemaValidator:
    """
    Validate and enforce data schemas
    """
    
    def __init__(self):
        self.schema = {}
    
    def infer_schema(self, df: pd.DataFrame) -> Dict:
        """
        Infer schema from dataframe
        """
        schema = {}
        
        for col in df.columns:
            schema[col] = {
                'dtype': str(df[col].dtype),
                'nullable': df[col].isnull().any(),
                'unique_count': df[col].nunique(),
                'sample_values': df[col].dropna().head(3).tolist()
            }
        
        self.schema = schema
        return schema
    
    def validate(self, df: pd.DataFrame) -> Dict:
        """
        Validate dataframe against schema
        """
        if not self.schema:
            raise ValueError("No schema defined")
        
        validation_report = {
            'valid': True,
            'errors': []
        }
        
        # Check columns
        expected_cols = set(self.schema.keys())
        actual_cols = set(df.columns)
        
        missing_cols = expected_cols - actual_cols
        extra_cols = actual_cols - expected_cols
        
        if missing_cols:
            validation_report['valid'] = False
            validation_report['errors'].append(f"Missing columns: {missing_cols}")
        
        if extra_cols:
            validation_report['errors'].append(f"Extra columns: {extra_cols}")
        
        # Check data types
        for col in actual_cols.intersection(expected_cols):
            expected_type = self.schema[col]['dtype']
            actual_type = str(df[col].dtype)
            
            if expected_type != actual_type:
                validation_report['valid'] = False
                validation_report['errors'].append(
                    f"{col}: Expected {expected_type}, got {actual_type}"
                )
        
        return validation_report