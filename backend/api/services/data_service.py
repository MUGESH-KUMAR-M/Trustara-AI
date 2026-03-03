"""
PostgreSQL-based Data Service with numpy type conversion
"""

import pandas as pd
import numpy as np
import uuid
import json
from typing import Optional, Dict, List
from datetime import datetime
import logging
import os
from pathlib import Path
from sqlalchemy import text
from database.db_manager import db_manager
import logging

logger = logging.getLogger(__name__)

from api.services.project_service import project_service
from api.services.audit_service import audit_service
from src.utils.serialization import to_json_serializable

# ... (imports)

class DataService:
    """
    Data storage service using PostgreSQL with proper type conversion
    """
    
    def __init__(self):
        self.db = db_manager
        self.data_dir = Path('data/processed')
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.data_store = {}  # In-memory fallback
        
        # Ensure database is initialized
        if not self.db.check_connection():
            logger.warning("Database not accessible")
    
    def _generate_id(self) -> str:
        """Generate unique file ID"""
        return str(uuid.uuid4())[:8]
    
    
    def store_data(self, df: pd.DataFrame, filename: str, project_id: str = 'default', user_id: int = None) -> str:
        """Store DataFrame with proper numpy type conversion"""
        if user_id is None:
            raise ValueError("user_id is required")

        # Ensure project exists and belongs to user
        if not project_service.ensure_project(project_id, user_id):
            raise ValueError(f"Project ownership verification failed for {project_id}")

        file_id = self._generate_id()
        
        # Save DataFrame to parquet
        file_path = self.data_dir / f"{file_id}.parquet"
        df.to_parquet(file_path, index=False)
        
        # Always store in memory for fast access
        self.data_store[file_id] = {
            'data': df,
            'metadata': {
                'filename': filename,
                'rows': len(df),
                'columns': len(df.columns)
            }
        }
        
        # Try to store metadata in database
        try:
            with self.db.get_session() as session:
                # Project already ensured above
                
                # Convert data types properly
                preview_data = df.head(10).to_dict('records')
                preview_converted = to_json_serializable(preview_data)
                
                query = text("""
                INSERT INTO datasets (
                    file_id, project_id, filename, file_path,
                    rows, columns, size_bytes, column_names, dtypes, preview
                ) VALUES (
                    :file_id, :project_id, :filename, :file_path,
                    :rows, :columns, :size_bytes, :column_names, :dtypes, :preview
                )
                """)
                
                session.execute(query, {
                    "file_id": file_id,
                    "project_id": project_id,
                    "filename": filename,
                    "file_path": str(file_path),
                    "rows": int(len(df)),
                    "columns": int(len(df.columns)),
                    "size_bytes": int(df.memory_usage(deep=True).sum()),
                    "column_names": json.dumps(df.columns.tolist()),
                    "dtypes": json.dumps({str(k): str(v) for k, v in df.dtypes.to_dict().items()}),
                    "preview": json.dumps(preview_converted)
                })
                session.commit()
                
                # Log audit trail
                self._log_audit_in_session(session, project_id, 'DATA_UPLOAD', 
                                          f'Uploaded {filename} ({len(df)} rows)')
                
                # Update specialized TrustAuditor
                auditor = audit_service.get_or_create_auditor(project_id)
                auditor.log_data_upload(str(file_path), df)
                
                session.commit()
                
                logger.info(f"✓ Stored dataset {file_id} in database")
        except Exception as e:
            logger.error(f"Error storing data in database: {e}")
            logger.warning(f"⚠ Data stored in memory only for {file_id}")
        
        return file_id
    
    def get_data(self, file_id: str, user_id: int = None) -> Optional[pd.DataFrame]:
        """Retrieve DataFrame (User ID check optional for now to avoid breaking everything)"""
        # TODO: Enforce user_id check by looking up file->project->user
        
        # Try memory first
        if file_id in self.data_store:
            return self.data_store[file_id]['data']
        
        # Try from disk
        file_path = self.data_dir / f"{file_id}.parquet"
        if file_path.exists():
            df = pd.read_parquet(file_path)
            # Cache in memory
            self.data_store[file_id] = {'data': df, 'metadata': {}}
            return df
        
        logger.warning(f"File not found: {file_id}")
        return None

    def get_file_metadata(self, file_id: str, user_id: int) -> Optional[dict]:
        """Get file metadata including project_id with ownership check"""
        try:
            query = """
            SELECT d.file_id, d.project_id, d.filename, p.user_id 
            FROM datasets d
            JOIN projects p ON d.project_id = p.project_id
            WHERE d.file_id = :file_id
            """
            result = self.db.fetch_one(query, {"file_id": file_id})
            
            if result:
                # Check ownership
                if result[3] != user_id:
                    logger.warning(f"Access denied for file {file_id} (User {user_id})")
                    return None
                    
                return {
                    "file_id": result[0],
                    "project_id": result[1],
                    "filename": result[2]
                }
            return None
        except Exception as e:
            logger.error(f"Error getting file metadata: {e}")
            return None

    
    def store_health_report(self, file_id: str, report: dict):
        """Store health report"""
        try:
            with self.db.get_session() as session:
                query = text("""
                INSERT INTO data_health_reports (file_id, overall_score, report_data)
                VALUES (:file_id, :overall_score, :report_data)
                """)
                
                session.execute(query, {
                    'file_id': file_id,
                    'overall_score': float(report.get('overall_score', 0)),
                    'report_data': json.dumps(to_json_serializable(report))
                })
                session.commit()
                
                logger.info(f"✓ Stored health report for {file_id}")
        except Exception as e:
            logger.error(f"Error storing health report: {e}")
    
    def get_health_report(self, file_id: str) -> Optional[dict]:
        """Get health report"""
        try:
            query = text("""
            SELECT report_data 
            FROM data_health_reports 
            WHERE file_id = :file_id
            ORDER BY created_at DESC
            LIMIT 1
            """)
            
            result = self.db.fetch_one(query, {'file_id': file_id})
            
            if result:
                return json.loads(result[0])
            return None
        except Exception as e:
            logger.error(f"Error getting health report: {e}")
            return None
    

    
    def list_datasets(self, project_id: str, user_id: int) -> List[dict]:
        """List all datasets in a project with ownership check"""
        try:
            query = """
            SELECT d.file_id, d.filename, d.rows, d.columns, d.uploaded_at
            FROM datasets d
            JOIN projects p ON d.project_id = p.project_id
            WHERE d.project_id = :project_id AND p.user_id = :user_id
            ORDER BY d.uploaded_at DESC
            """
            results = self.db.fetch_all(query, {"project_id": project_id, "user_id": user_id})
            
            return [
                {
                    "file_id": r[0],
                    "filename": r[1],
                    "rows": r[2],
                    "columns": r[3],
                    "uploaded_at": r[4].isoformat() if r[4] else None
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Error listing datasets: {e}")
            return []

    def list_all_datasets(self, user_id: int) -> List[dict]:
        """List every dataset uploaded by the user, across all projects.
        Uses a LEFT JOIN so datasets without a matching project row are still returned."""
        try:
            query = """
            SELECT DISTINCT d.file_id, d.filename, d.rows, d.columns, d.uploaded_at
            FROM datasets d
            LEFT JOIN projects p ON d.project_id = p.project_id
            WHERE p.user_id = :user_id OR d.project_id = :user_default
            ORDER BY d.uploaded_at DESC
            """
            results = self.db.fetch_all(query, {"user_id": user_id, "user_default": f"default_{user_id}"})
            
            return [
                {
                    "file_id": r[0],
                    "filename": r[1],
                    "rows": r[2],
                    "columns": r[3],
                    "uploaded_at": r[4].isoformat() if r[4] else None
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Error listing all datasets: {e}")
            return []

    def _log_audit_in_session(self, session, project_id: str, action: str, description: str):
        """Log audit trail (within session)"""
        try:
            query = text("""
            INSERT INTO audit_logs (project_id, action, description)
            VALUES (:project_id, :action, :description)
            """)
            
            session.execute(query, {
                'project_id': project_id,
                'action': action,
                'description': description
            })
        except Exception as e:
            logger.error(f"Error logging audit: {e}")