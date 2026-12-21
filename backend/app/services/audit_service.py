"""
Audit service for managing audit trails
"""

import os
from typing import Optional


from app.services.legacy.trust_auditor import TrustAuditor
from app.core.logging import get_logger

logger = get_logger(__name__)


class AuditService:
    """
    Audit trail management service
    """
    
    """Stateless: every call reads the project's persisted audit trail, so any
    API replica sees the same data (no per-process cache; M3-08)."""

    def __init__(self, audit_dir: str = "outputs/audit_logs") -> None:
        self.audit_dir = audit_dir

    def _path(self, project_id: str) -> str:
        from app.services.legacy.trust_auditor import _safe_filename_component
        return os.path.join(self.audit_dir, f"{_safe_filename_component(project_id)}_audit.json")

    def get_or_create_auditor(self, project_id: str) -> TrustAuditor:
        """Load (or start) the project's audit trail."""
        return TrustAuditor(project_id, audit_dir=self.audit_dir)

    def get_auditor(self, project_id: str) -> Optional[TrustAuditor]:
        """The project's audit trail, or None if nothing was ever recorded."""
        if not os.path.exists(self._path(project_id)):
            logger.info("auditor_not_found", project_id=project_id)
            return None
        return TrustAuditor(project_id, audit_dir=self.audit_dir)

    def list_projects(self) -> list:
        """Projects with a recorded audit trail."""
        if not os.path.isdir(self.audit_dir):
            return []
        return sorted(f[: -len("_audit.json")] for f in os.listdir(self.audit_dir) if f.endswith("_audit.json"))

    def get_storage_stats(self) -> dict:
        projects = self.list_projects()
        return {
            "total_projects": len(projects),
            "total_actions": sum(len(TrustAuditor(p, audit_dir=self.audit_dir).audit_log) for p in projects),
        }


audit_service = AuditService()