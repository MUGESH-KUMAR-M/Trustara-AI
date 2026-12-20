import uuid
import json
import joblib
import os
from typing import Optional, List
from pathlib import Path
from sqlalchemy import text

from app.db.db_manager import db_manager
from app.services.project_service import project_service
from trustara_engine.serialization import to_json_serializable
from app.core.logging import get_logger

logger = get_logger(__name__)

def _decode_json_column(value, default):
    """
    Decode a column stored as JSON text.

    Postgres may hand back a parsed object while SQLite hands back a string,
    so callers cannot assume either shape.
    """
    if value is None:
        return default
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8")
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return default
    return value


class ModelService:
    """
    Model storage service using PostgreSQL
    """
    
    def __init__(self):
        self.db = db_manager
        self.models_dir = Path('models/saved')
        self.models_dir.mkdir(parents=True, exist_ok=True)
        # Cache builders in memory for prediction speed, but source of truth is DB
        self.model_cache = {} 
    
    async def store_model(self, builder, results: dict, project_id: str = 'default', user_id: int = None) -> str:
        """Store trained model in DB and filesystem"""
        if user_id is None:
            # Fallback for now, but should be enforced
            logger.warning("store_model_without_user_check")
        
        # Ensure project exists (if user_id provided)
        if user_id:
            await project_service.ensure_project(project_id, user_id)
            
        model_id = str(uuid.uuid4())[:8]
        
        # Save model file (joblib)
        model_path = self.models_dir / f"{model_id}.joblib"
        joblib.dump(builder, model_path)
        
        # Cache
        self.model_cache[model_id] = builder
        
        # Store metadata in DB
        try:
            async with self.db.get_session() as session:
                query = text("""
                INSERT INTO models (
                    model_id, project_id, model_type, problem_type,
                    target_column, feature_columns, performance_metrics, model_path
                ) VALUES (
                    :model_id, :project_id, :model_type, :problem_type,
                    :target_column, :feature_columns, :performance_metrics, :model_path
                )
                """)
                
                await session.execute(query, {
                    "model_id": model_id,
                    "project_id": project_id,
                    "model_type": results["model_type"],
                    "problem_type": results["problem_type"],
                    "target_column": results.get("target_column", "unknown"),
                    "feature_columns": json.dumps(results.get("feature_columns", [])),
                    "performance_metrics": json.dumps(to_json_serializable(results["performance"])),
                    "model_path": str(model_path)
                })
                await session.commit()
                logger.info("model_stored", model_id=model_id)
        except Exception:
            logger.exception("model_store_failed", model_id=model_id)
        
        return model_id
    
    async def get_model(self, model_id: str, user_id: int = None):
        """Retrieve model builder by ID with ownership check"""
        # Check ownership first if user_id is provided
        if user_id:
            query = """
            SELECT m.model_id 
            FROM models m
            JOIN projects p ON m.project_id = p.project_id
            WHERE m.model_id = :model_id AND p.user_id = :user_id
            """
            owner_check = await self.db.fetch_one(query, {"model_id": model_id, "user_id": user_id})
            if not owner_check:
                logger.warning("model_access_denied", model_id=model_id, user_id=user_id)
                return None
        
        # Check cache first
        if model_id in self.model_cache:
            return self.model_cache[model_id]
        
        # Load from disk if exists
        try:
            # Get path from DB
            query = "SELECT model_path FROM models WHERE model_id = :model_id"
            result = await self.db.fetch_one(query, {"model_id": model_id})
            
            if result:
                model_path = result[0]
                if os.path.exists(model_path):
                    builder = joblib.load(model_path)
                    self.model_cache[model_id] = builder
                    return builder
        except Exception:
            logger.exception("model_retrieve_failed", model_id=model_id)
            
        return None
    
    async def list_models(self, user_id: int = None, project_id: str = None) -> List[dict]:
        """List all models for a user, optionally filtered by project"""
        try:
            if project_id:
                # Always constrain by owner as well - filtering by project_id
                # alone allowed listing another user's models.
                query = """
                SELECT m.model_id, m.project_id, m.model_type, m.problem_type, 
                       m.performance_metrics, m.created_at, m.feature_columns, m.target_column
                FROM models m
                JOIN projects p ON m.project_id = p.project_id
                WHERE m.project_id = :project_id AND p.user_id = :user_id
                """
                if user_id is None:
                    return []
                params = {"project_id": project_id, "user_id": user_id}
            elif user_id:
                query = """
                SELECT m.model_id, m.project_id, m.model_type, m.problem_type,
                       m.performance_metrics, m.created_at, m.feature_columns, m.target_column
                FROM models m
                JOIN projects p ON m.project_id = p.project_id
                WHERE p.user_id = :user_id
                """
                params = {"user_id": user_id}
            else:
                return []
            
            results = await self.db.fetch_all(query, params)
            
            models = []
            for result in results:
                feature_columns = _decode_json_column(result[6], default=[])
                performance = _decode_json_column(result[4], default={})
                
                models.append({
                    'model_id': result[0],
                    'project_id': result[1],
                    'model_type': result[2],
                    'problem_type': result[3],
                    'performance': performance,
                    'created_at': str(result[5]),
                    'feature_columns': feature_columns or [],
                    'target_column': result[7] or '',
                })
            
            return models
        except Exception:
            logger.exception("model_list_failed")
            return []

    async def get_model_info(self, model_id: str, user_id: int = None) -> Optional[dict]:
        """
        Get model information from DB.

        SECURITY: when user_id is supplied the lookup is scoped to models in
        that user's projects. Without this, /api/models/model/{id} leaked
        another tenant's model type, metrics, target and feature names.
        """
        try:
            if user_id is not None:
                query = """
                SELECT m.model_id, m.project_id, m.model_type, m.problem_type,
                       m.performance_metrics, m.created_at, m.feature_columns, m.target_column
                FROM models m
                JOIN projects p ON m.project_id = p.project_id
                WHERE m.model_id = :model_id AND p.user_id = :user_id
                """
                params = {"model_id": model_id, "user_id": user_id}
            else:
                query = """
                SELECT model_id, project_id, model_type, problem_type, performance_metrics,
                       created_at, feature_columns, target_column
                FROM models WHERE model_id = :model_id
                """
                params = {"model_id": model_id}

            result = await self.db.fetch_one(query, params)

            if result:
                # Both columns are stored as JSON text. feature_columns was
                # being decoded but performance was not, so callers received a
                # raw string where they expected an object — headlineMetric()
                # and the export model card both silently saw no metrics.
                feature_columns = _decode_json_column(result[6], default=[])
                performance = _decode_json_column(result[4], default={})
                return {
                    'model_id': result[0],
                    'project_id': result[1],
                    'model_type': result[2],
                    'problem_type': result[3],
                    'performance': performance,
                    'created_at': str(result[5]),
                    'feature_columns': feature_columns,
                    'target_column': result[7] or '',
                }
        except Exception:
            logger.exception("model_info_failed", model_id=model_id)
        return None
    

    def delete_model(self, model_id: str) -> bool:
        """Delete stored model"""
        try:
            # Get path
            query = "SELECT model_path FROM models WHERE model_id = :model_id"
            result = self.db.fetch_one(query, {"model_id": model_id})
            
            if result:
                # Delete from DB
                delete_query = "DELETE FROM models WHERE model_id = :model_id"
                with self.db.get_session() as session:
                    session.execute(text(delete_query), {"model_id": model_id})
                    session.commit()
                
                # Delete file
                model_path = result[0]
                if os.path.exists(model_path):
                    os.remove(model_path)
                    
                # Clear cache
                if model_id in self.model_cache:
                    del self.model_cache[model_id]
                    
                return True
        except Exception:
            logger.exception("model_delete_failed", model_id=model_id)
        return False