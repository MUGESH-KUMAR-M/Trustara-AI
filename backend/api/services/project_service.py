"""
Project Service for managing User Projects
"""
import logging
import re
from typing import List, Optional
from sqlalchemy import text
from database.db_manager import db_manager

logger = logging.getLogger(__name__)

# project_id is client-supplied on upload and ends up in filesystem paths
# (audit logs, report exports) and storage keys. Restrict it to a safe charset.
PROJECT_ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')


def is_valid_project_id(project_id: str) -> bool:
    """True if project_id is safe to use in paths and storage keys."""
    return bool(project_id and PROJECT_ID_RE.match(str(project_id)))

class ProjectService:
    def __init__(self):
        self.db = db_manager

    async def ensure_project(self, project_id: str, user_id: int, name: str = None, description: str = None) -> bool:
        """
        Ensure project exists and belongs to user.
        If not exists, create it.
        If exists but belongs to another user, return False (Ownership Error).
        """
        if not is_valid_project_id(project_id):
            logger.warning(f"Rejected unsafe project_id: {project_id!r}")
            return False

        try:
            async with self.db.get_session() as session:
                # Check existence
                query = text("SELECT user_id FROM projects WHERE project_id = :project_id")
                result = await session.execute(query, {"project_id": project_id})
                result = result.fetchone()

                if result:
                    # Project exists, check ownership
                    existing_user_id = result[0]
                    if existing_user_id == user_id:
                        return True
                    else:
                        logger.warning(f"Project {project_id} belongs to user {existing_user_id}, not {user_id}")
                        return False
                
                # Create new project
                insert_query = text("""
                    INSERT INTO projects (project_id, user_id, name, description)
                    VALUES (:project_id, :user_id, :name, :description)
                """)
                await session.execute(insert_query, {
                    "project_id": project_id,
                    "user_id": user_id,
                    "name": name or f"Project {project_id}",
                    "description": description or "Auto-created project"
                })
                await session.commit()
                logger.info(f"✓ Created project {project_id} for user {user_id}")
                return True

        except Exception as e:
            logger.error(f"Error ensuring project: {e}")
            return False

    async def list_user_projects(self, user_id: int) -> List[dict]:
        """List all projects for a user"""
        try:
            query = "SELECT project_id, name, description, created_at FROM projects WHERE user_id = :user_id"
            results = await self.db.fetch_all(query, {"user_id": user_id})
            
            return [
                {
                    "project_id": r[0],
                    "name": r[1],
                    "description": r[2],
                    "created_at": r[3]
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Error listing projects: {e}")
            return []

    async def verify_project_access(self, project_id: str, user_id: int) -> bool:
        """Verify if user has access to project"""
        try:
            query = "SELECT 1 FROM projects WHERE project_id = :project_id AND user_id = :user_id"
            result = await self.db.fetch_one(query, {"project_id": project_id, "user_id": user_id})
            return result is not None
        except Exception as e:
            logger.error(f"Error verifying project access: {e}")
            return False

project_service = ProjectService()
