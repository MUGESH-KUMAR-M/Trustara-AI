"""
Natural Language Interface for querying data and models
"""

import re
from typing import Dict, List, Optional


class NLPInterface:
    """
    Process natural language queries about data and models
    """
    
    def __init__(self):
        self.query_patterns = {
            'correlation': r'correlat|relationship|related|connect',
            'distribution': r'distribut|spread|range|histogram',
            'outlier': r'outlier|anomal|unusual|weird|strange',
            'missing': r'missing|null|nan|empty|blank',
            'trend': r'trend|over time|temporal|timeseries',
            'summary': r'summary|overview|describe|show me',
            'prediction': r'predict|forecast|estimate',
            'explain': r'explain|why|how|reason|because'
        }
    
    def parse_query(self, query: str) -> Dict:
        """
        Parse natural language query and determine intent
        """
        query_lower = query.lower()
        
        intent = None
        entities = []
        
        # Determine intent
        for intent_type, pattern in self.query_patterns.items():
            if re.search(pattern, query_lower):
                intent = intent_type
                break
        
        if intent is None:
            intent = 'general'
        
        # Extract entities (column names, values, etc.)
        # This is simplified - in production, use NER
        
        return {
            'intent': intent,
            'entities': entities,
            'original_query': query
        }
    
    def generate_response_template(self, intent: str) -> str:
        """
        Generate response template based on intent
        """
        templates = {
            'correlation': "Here are the correlations I found: {results}",
            'distribution': "The distribution shows: {results}",
            'outlier': "Outliers detected: {results}",
            'missing': "Missing value analysis: {results}",
            'trend': "Trend analysis reveals: {results}",
            'summary': "Summary: {results}",
            'prediction': "Prediction: {results}",
            'explain': "Explanation: {results}"
        }
        
        return templates.get(intent, "Here's what I found: {results}")