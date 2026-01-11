import json
import os
from collections import Counter
from typing import Dict, Any, Optional

class RepairLearner:
    """
    AI Guardian component that learns from user data cleaning actions 
    to provide smarter recommendations over time.
    """
    
    def __init__(self, history_file: str = "repair_history.json"):
        self.history_file = history_file
        self.history = self._load_history()
        
    def _load_history(self) -> Dict[str, Any]:
        """Load learning history from disk"""
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading repair history: {e}")
                return {"actions": {}}
        return {"actions": {}}
        
    def _save_history(self):
        """Save learning history to disk"""
        try:
            with open(self.history_file, 'w') as f:
                json.dump(self.history, f, indent=2)
        except Exception as e:
            print(f"Error saving repair history: {e}")

    def learn_from_action(self, issue_type: str, column_name: str, action_taken: str, context: Optional[Dict] = None):
        """
        Record a user's decision to improve future recommendations.
        
        Args:
            issue_type: The type of data quality issue (e.g., 'missing_values', 'outlier')
            column_name: The name of the column (used to learn column-specific preferences)
            action_taken: The action the user applied (e.g., 'impute_mean', 'drop_row')
            context: Additional context like data type or error magnitude
        """
        key = f"{issue_type}"
        
        if "actions" not in self.history:
            self.history["actions"] = {}
            
        if key not in self.history["actions"]:
            self.history["actions"][key] = []
            
        record = {
            "action": action_taken,
            "timestamp": "iso_timestamp_here", # simplified for now
            "context": context or {}
        }
        
        self.history["actions"][key].append(record)
        self._save_history()
        
    def get_recommendation(self, issue_type: str, column_name: str = None) -> Optional[str]:
        """
        Get the recommended action based on historical patterns.
        
        Returns:
            The most frequent action taken for this issue type, or None if no history.
        """
        if "actions" not in self.history:
            return None
            
        key = issue_type
        if key not in self.history["actions"]:
            return None
            
        actions = [r["action"] for r in self.history["actions"][key]]
        if not actions:
            return None
            
        # Return most common action
        most_common = Counter(actions).most_common(1)
        return most_common[0][0]
