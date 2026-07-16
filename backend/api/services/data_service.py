"""
Async PostgreSQL-based Data Service with S3 Storage
"""

import pandas as pd
import numpy as np
import uuid
import json
import io
from typing import Optional, Dict, List
from datetime import datetime
import logging
import os
from pathlib import Path
import boto3
from sqlalchemy import text
from database.db_manager import db_manager

logger = logging.getLogger(__name__)

from api.services.project_service import project_service
from api.services.audit_service import audit_service
from src.utils.serialization import to_json_serializable

# Storage Configuration
USE_CLOUD_STORAGE = os.getenv('USE_CLOUD_STORAGE', 'false').lower() == 'true'
LOCAL_STORAGE_DIR = Path('outputs/datasets')
LOCAL_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

# S3 Configuration
S3_BUCKET = os.getenv('S3_BUCKET_NAME', 'trustai-datasets')
S3_ENDPOINT = os.getenv('S3_ENDPOINT_URL', None)
try:
    s3_client = boto3.client(
        's3',
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID', 'minioadmin'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY', 'minioadmin')
    )
except Exception as e:
    logger.warning(f"Failed to initialize S3 client: {e}")
    s3_client = None

class DataService:
    """
    Data storage service using PostgreSQL and S3
    """
    
    def __init__(self):
        self.db = db_manager
        
    def _generate_id(self) -> str:
        return str(uuid.uuid4())[:8]
        
    async def store_data(self, df: pd.DataFrame, filename: str, project_id: str = 'default', user_id: int = None, is_cleaned: bool = False, clean_type: str = None, parent_file_id: str = None, cleaning_details: dict = None) -> str:
        if user_id is None:
            raise ValueError("user_id is required")

        file_id = self._generate_id()
        s3_key = f"{project_id}/{file_id}.parquet"
        
        # Save DataFrame to parquet buffer and upload to S3 or locally
        if USE_CLOUD_STORAGE and s3_client:
            buffer = io.BytesIO()
            df.to_parquet(buffer, index=False)
            buffer.seek(0)
            s3_client.upload_fileobj(buffer, S3_BUCKET, s3_key)
            file_path = f"s3://{S3_BUCKET}/{s3_key}"
        else:
            local_path = LOCAL_STORAGE_DIR / s3_key
            local_path.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(local_path, index=False)
            file_path = f"local://{local_path.as_posix()}"
        
        try:
            await project_service.ensure_project(project_id, user_id, name=f"Project {project_id}")
            async with self.db.get_session() as session:
                preview_converted = json.loads(df.head(10).to_json(orient='records', date_format='iso'))
                
                query = text("""
                INSERT INTO datasets (
                    file_id, project_id, filename, file_path,
                    rows, columns, size_bytes, column_names, dtypes, preview,
                    is_cleaned, clean_type, parent_file_id, cleaning_details, cleaned_at
                ) VALUES (
                    :file_id, :project_id, :filename, :file_path,
                    :rows, :columns, :size_bytes, :column_names, :dtypes, :preview,
                    :is_cleaned, :clean_type, :parent_file_id, :cleaning_details, :cleaned_at
                )
                """)
                
                cleaned_at = datetime.utcnow() if is_cleaned else None
                
                await session.execute(query, {
                    "file_id": file_id,
                    "project_id": project_id,
                    "filename": filename,
                    "file_path": file_path,
                    "rows": int(len(df)),
                    "columns": int(len(df.columns)),
                    "size_bytes": int(df.memory_usage(deep=True).sum()),
                    "column_names": json.dumps(df.columns.tolist()),
                    "dtypes": json.dumps({str(k): str(v) for k, v in df.dtypes.items()}),
                    "preview": json.dumps(preview_converted),
                    "is_cleaned": is_cleaned,
                    "clean_type": clean_type,
                    "parent_file_id": parent_file_id,
                    "cleaning_details": json.dumps(cleaning_details) if cleaning_details else None,
                    "cleaned_at": cleaned_at
                })
                
                auditor = audit_service.get_or_create_auditor(project_id)
                auditor.log_data_upload(file_path, df)
                
                logger.info(f"✓ Stored dataset {file_id} in database and S3")
        except Exception as e:
            logger.error(f"Error storing data in database: {e}")
        
        return file_id
    
    async def get_data(self, file_id: str, user_id: int = None) -> Optional[pd.DataFrame]:
        try:
            query = "SELECT file_path, project_id FROM datasets WHERE file_id = :file_id"
            result = await self.db.fetch_one(query, {"file_id": file_id})
            if not result:
                return None
            file_path = result[0]
            s3_key = f"{result[1]}/{file_id}.parquet"
            
            if file_path.startswith("s3://") and s3_client:
                obj = s3_client.get_object(Bucket=S3_BUCKET, Key=s3_key)
                buffer = io.BytesIO(obj['Body'].read())
                df = pd.read_parquet(buffer)
                return df
            elif file_path.startswith("local://"):
                local_path = file_path.replace("local://", "")
                if os.path.exists(local_path):
                    return pd.read_parquet(local_path)
                    
            return pd.DataFrame() # Mock return if no file found
        except Exception as e:
            logger.error(f"Error retrieving data from S3: {e}")
            return None

    async def get_file_metadata(self, file_id: str, user_id: int) -> Optional[dict]:
        try:
            query = """
            SELECT d.file_id, d.project_id, d.filename, p.user_id 
            FROM datasets d
            JOIN projects p ON d.project_id = p.project_id
            WHERE d.file_id = :file_id
            """
            result = await self.db.fetch_one(query, {"file_id": file_id})
            
            if result:
                if result[3] != user_id:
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
    
    async def store_health_report(self, file_id: str, report: dict):
        try:
            async with self.db.get_session() as session:
                query = text("""
                INSERT INTO data_health_reports (file_id, overall_score, report_data)
                VALUES (:file_id, :overall_score, :report_data)
                """)
                
                await session.execute(query, {
                    'file_id': file_id,
                    'overall_score': float(report.get('overall_score', 0)),
                    'report_data': json.dumps(to_json_serializable(report))
                })
        except Exception as e:
            logger.error(f"Error storing health report: {e}")
    
    async def get_health_report(self, file_id: str) -> Optional[dict]:
        try:
            query = """
            SELECT report_data 
            FROM data_health_reports 
            WHERE file_id = :file_id
            ORDER BY created_at DESC
            LIMIT 1
            """
            result = await self.db.fetch_one(query, {'file_id': file_id})
            
            if result:
                report = result[0]
                if isinstance(report, (str, bytes, bytearray)):
                    return json.loads(report)
                return report
            return None
        except Exception as e:
            logger.error(f"Error getting health report: {e}")
            return None

    async def list_datasets(self, project_id: str, user_id: int) -> List[dict]:
        try:
            query = """
            SELECT d.file_id, d.filename, d.rows, d.columns, d.uploaded_at, d.is_cleaned
            FROM datasets d
            JOIN projects p ON d.project_id = p.project_id
            WHERE d.project_id = :project_id AND p.user_id = :user_id
            ORDER BY d.uploaded_at DESC
            """
            results = await self.db.fetch_all(query, {"project_id": project_id, "user_id": user_id})
            
            return [
                {
                    "file_id": r[0],
                    "filename": r[1],
                    "rows": r[2],
                    "columns": r[3],
                    "uploaded_at": r[4].isoformat() if r[4] else None,
                    "is_cleaned": bool(r[5]) if r[5] is not None else False
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Error listing datasets: {e}")
            return []

    async def list_all_datasets(self, user_id: int) -> List[dict]:
        try:
            query = """
            SELECT DISTINCT d.file_id, d.filename, d.rows, d.columns, d.uploaded_at, d.is_cleaned
            FROM datasets d
            LEFT JOIN projects p ON d.project_id = p.project_id
            WHERE p.user_id = :user_id OR d.project_id = :user_default
            ORDER BY d.uploaded_at DESC
            """
            results = await self.db.fetch_all(query, {"user_id": user_id, "user_default": f"default_{user_id}"})
            
            return [
                {
                    "file_id": r[0],
                    "filename": r[1],
                    "rows": r[2],
                    "columns": r[3],
                    "uploaded_at": r[4].isoformat() if r[4] else None,
                    "is_cleaned": bool(r[5]) if r[5] is not None else False
                }
                for r in results
            ]
        except Exception as e:
            logger.error(f"Error listing all datasets: {e}")
            return []

data_service = DataService()