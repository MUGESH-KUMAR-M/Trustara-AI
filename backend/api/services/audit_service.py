"""
Audit service for managing audit trails
"""

from typing import Optional, Dict
from datetime import datetime
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.trust_auditor import TrustAuditor


class AuditService:
    """
    Audit trail management service
    """
    
    def __init__(self):
        self.auditors: Dict[str, TrustAuditor] = {}
    
    def get_or_create_auditor(self, project_id: str) -> TrustAuditor:
        """Get existing auditor or create new one"""
        if project_id not in self.auditors:
            self.auditors[project_id] = TrustAuditor(project_id)
            print(f"✓ Created new auditor for project: {project_id}")
        return self.auditors[project_id]
    
    def get_auditor(self, project_id: str) -> Optional[TrustAuditor]:
        """Get existing auditor"""
        auditor = self.auditors.get(project_id)
        
        if auditor:
            print(f"✓ Retrieved auditor for project: {project_id}")
        else:
            print(f"✗ Auditor not found: {project_id}")
        
        return auditor
    
    def list_projects(self) -> list:
        """List all audited projects"""
        return list(self.auditors.keys())
    
    def get_storage_stats(self) -> dict:
        """Get storage statistics"""
        total_actions = sum(
            len(auditor.audit_log) 
            for auditor in self.auditors.values()
        )
        
        return {
            'total_projects': len(self.auditors),
            'total_actions': total_actions
        }

audit_service = AuditService()