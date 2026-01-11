"""
Generate standardized model documentation (Model Cards)
"""

from typing import Dict
import json


class ModelCard:
    """
    Create and manage model cards for documentation
    """
    
    def __init__(self):
        self.card = {
            'model_details': {},
            'intended_use': {},
            'factors': {},
            'metrics': {},
            'evaluation_data': {},
            'training_data': {},
            'quantitative_analyses': {},
            'ethical_considerations': {},
            'caveats_and_recommendations': {}
        }
    
    def create_card(
        self,
        model_name: str,
        model_type: str,
        performance_metrics: Dict,
        training_info: Dict,
        limitations: list,
        recommendations: list
    ) -> Dict:
        """
        Create complete model card
        """
        
        self.card['model_details'] = {
            'name': model_name,
            'type': model_type,
            'version': '1.0',
            'date': training_info.get('date', 'Unknown')
        }
        
        self.card['metrics'] = performance_metrics
        self.card['training_data'] = training_info
        self.card['caveats_and_recommendations'] = {
            'limitations': limitations,
            'recommendations': recommendations
        }
        
        return self.card
    
    def to_json(self) -> str:
        """Export as JSON"""
        return json.dumps(self.card, indent=2)
    
    def to_markdown(self) -> str:
        """Export as Markdown"""
        md = f"# Model Card: {self.card['model_details'].get('name', 'Unknown')}\n\n"
        
        for section, content in self.card.items():
            md += f"## {section.replace('_', ' ').title()}\n\n"
            md += f"```json\n{json.dumps(content, indent=2)}\n```\n\n"
        
        return md