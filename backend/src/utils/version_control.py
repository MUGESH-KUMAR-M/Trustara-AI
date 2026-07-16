"""
Version control for data and models
"""

import hashlib
import pickle
import json
from datetime import datetime
from typing import Any, Dict


class VersionControl:
    """
    Track versions of data and models
    """
    
    def __init__(self):
        self.versions = {}
    
    def create_version(
        self,
        object_type: str,
        object_data: Any,
        metadata: Dict = None
    ) -> str:
        """
        Create a new version
        """
        # Generate hash
        version_hash = self._generate_hash(object_data)
        
        # Store version info
        self.versions[version_hash] = {
            'type': object_type,
            'timestamp': datetime.now().isoformat(),
            'metadata': metadata or {}
        }
        
        return version_hash
    
    def _generate_hash(self, data: Any) -> str:
        """Generate hash for data"""
        data_str = str(data)
        return hashlib.sha256(data_str.encode()).hexdigest()[:16]
    
    def get_version_info(self, version_hash: str) -> Dict:
        """Get information about a version"""
        return self.versions.get(version_hash, {})