import uuid
import json
import joblib
import os
from typing import Optional, Dict, List
from datetime import datetime
from pathlib import Path
from sqlalchemy import text

from database.db_manager import db_manager
from api.services.project_service import project_service
from src.utils.serialization import to_json_serializable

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
    
    def store_model(self, builder, results: dict, project_id: str = 'default', user_id: int = None) -> str:
        """Store trained model in DB and filesystem"""
        if user_id is None:
            # Fallback for now, but should be enforced
            print("Warning: user_id explicit check skipped in store_model (using default project rules)")
        
        # Ensure project exists (if user_id provided)
        if user_id:
            project_service.ensure_project(project_id, user_id)
            
        model_id = str(uuid.uuid4())[:8]
        
        # Save model file (joblib)
        model_path = self.models_dir / f"{model_id}.joblib"
        joblib.dump(builder, model_path)
        
        # Cache
        self.model_cache[model_id] = builder
        
        # Store metadata in DB
        try:
            with self.db.get_session() as session:
                query = text("""
                INSERT INTO models (
                    model_id, project_id, model_type, problem_type,
                    target_column, feature_columns, performance_metrics, model_path
                ) VALUES (
                    :model_id, :project_id, :model_type, :problem_type,
                    :target_column, :feature_columns, :performance_metrics, :model_path
                )
                """)
                
                session.execute(query, {
                    "model_id": model_id,
                    "project_id": project_id,
                    "model_type": results["model_type"],
                    "problem_type": results["problem_type"],
                    "target_column": results.get("target_column", "unknown"),
                    "feature_columns": json.dumps(results.get("feature_columns", [])),
                    "performance_metrics": json.dumps(to_json_serializable(results["performance"])),
                    "model_path": str(model_path)
                })
                session.commit()
                print(f"✓ Stored model {model_id} in database")
        except Exception as e:
            print(f"Error storing model in DB: {e}")
        
        return model_id
    
    def get_model(self, model_id: str, user_id: int = None):
        """Retrieve model builder by ID with ownership check"""
        # Check ownership first if user_id is provided
        if user_id:
            query = """
            SELECT m.model_id 
            FROM models m
            JOIN projects p ON m.project_id = p.project_id
            WHERE m.model_id = :model_id AND p.user_id = :user_id
            """
            owner_check = self.db.fetch_one(query, {"model_id": model_id, "user_id": user_id})
            if not owner_check:
                print(f"Warning: Access denied for model {model_id} (User {user_id})")
                return None
        
        # Check cache first
        if model_id in self.model_cache:
            return self.model_cache[model_id]
        
        # Load from disk if exists
        try:
            # Get path from DB
            query = "SELECT model_path FROM models WHERE model_id = :model_id"
            result = self.db.fetch_one(query, {"model_id": model_id})
            
            if result:
                model_path = result[0]
                if os.path.exists(model_path):
                    builder = joblib.load(model_path)
                    self.model_cache[model_id] = builder
                    return builder
        except Exception as e:
            print(f"Error retrieving model: {e}")
            
        return None
    
    def get_model_info(self, model_id: str) -> Optional[dict]:
        """Get model information from DB"""
        try:
            query = """
            SELECT model_id, project_id, model_type, problem_type, performance_metrics,
                   created_at, feature_columns, target_column
            FROM models WHERE model_id = :model_id
            """
            result = self.db.fetch_one(query, {"model_id": model_id})

            if result:
                feature_columns = result[6]
                if isinstance(feature_columns, str):
                    import json as _json
                    feature_columns = _json.loads(feature_columns)
                return {
                    'model_id': result[0],
                    'project_id': result[1],
                    'model_type': result[2],
                    'problem_type': result[3],
                    'performance': result[4],
                    'created_at': str(result[5]),
                    'feature_columns': feature_columns or [],
                    'target_column': result[7] or '',
                }
        except Exception as e:
            print(f"Error getting model info: {e}")
        return None
    
    def list_models(self, user_id: int = None) -> List[dict]:
        """List all trained models (optionally filtered by user)"""
        try:
            if user_id:
                query = """
                SELECT m.model_id, m.project_id, m.model_type, m.problem_type, m.performance_metrics, m.created_at
                FROM models m
                JOIN projects p ON m.project_id = p.project_id
                WHERE p.user_id = :user_id
                ORDER BY m.created_at DESC
                """
                results = self.db.fetch_all(query, {"user_id": user_id})
            else:
                query = """
                SELECT model_id, project_id, model_type, problem_type, performance_metrics, created_at
                FROM models ORDER BY created_at DESC
                """
                results = self.db.fetch_all(query)
            
            return [
                {
                    'model_id': r[0],
                    'project_id': r[1],
                    'model_type': r[2],
                    'problem_type': r[3],
                    'performance': r[4],
                    'created_at': str(r[5])
                }
                for r in results
            ]
        except Exception as e:
            print(f"Error listing models: {e}")
            return []
    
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
        except Exception as e:
            print(f"Error deleting model: {e}")
        return False