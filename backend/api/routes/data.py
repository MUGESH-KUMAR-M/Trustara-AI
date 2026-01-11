"""
Data upload and health check endpoints
"""

from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
import pandas as pd
import io
from typing import Optional
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.data_health_checker import DataHealthChecker
from api.services.data_service import DataService
from api.services.audit_service import audit_service
from src.utils.serialization import to_json_serializable
from src.visualization.interactive_plots import InteractivePlots
from src.preprocessing.drift_monitor import DriftMonitor
from src.preprocessing.schema_validator import SchemaValidator
from src.utils.report_generator import ReportGenerator

from api.dependencies import get_current_active_user
from fastapi import APIRouter, File, UploadFile, HTTPException, Depends, Form
from fastapi.responses import Response

# ... (imports)

router = APIRouter()
data_service = DataService()


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    project_id: str = Form("default"),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Upload CSV or Excel file and return basic info
    Supported formats: .csv, .xlsx, .xls
    Requires Authentication
    """
    try:
        # Validate file type
        supported_extensions = ['.csv', '.xlsx', '.xls']
        file_ext = '.' + file.filename.split('.')[-1].lower()
        
        if file_ext not in supported_extensions:
            raise HTTPException(
                400, 
                f"Unsupported file type. Supported formats: {', '.join(supported_extensions)}"
            )
        
        # Validate file size (200MB max)
        contents = await file.read()
        if len(contents) > 200 * 1024 * 1024:  # 200MB
            raise HTTPException(400, "File size exceeds 200MB limit")
        
        # Read file based on extension
        try:
            if file_ext == '.csv':
                df = pd.read_csv(io.BytesIO(contents))
            elif file_ext in ['.xlsx', '.xls']:
                df = pd.read_excel(io.BytesIO(contents), engine='openpyxl' if file_ext == '.xlsx' else None)
            else:
                raise HTTPException(400, f"Unsupported file extension: {file_ext}")
        except Exception as read_error:
            raise HTTPException(400, f"Failed to read {file_ext} file: {str(read_error)}")
        
        # Validate data
        if df.empty:
            raise HTTPException(400, "File is empty")
        
        if len(df.columns) == 0:
            raise HTTPException(400, "No columns found in file")
        
        # Handle default project naming collision
        # If project_id is "default", we namespace it to the user to avoid ownership conflicts
        # effective_project_id = f"default_{current_user['id']}" if project_id == "default" else project_id
        # Actually, let's keep it simple: always ensure the project ID is unique to user if it's "default"
        
        if project_id == "default":
            project_id = f"default_{current_user['id']}"

        # Store in service (Identify user)
        try:
            file_id = data_service.store_data(
                df, 
                file.filename, 
                project_id=project_id,
                user_id=current_user['id']
            )
        except ValueError as ve:
            raise HTTPException(403, str(ve))

        
        # Get basic info
        info = {
            "file_id": file_id,
            "filename": file.filename,
            "file_type": file_ext.replace('.', '').upper(),
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": df.columns.tolist(),
            "dtypes": {str(k): str(v) for k, v in df.dtypes.to_dict().items()},
            "memory_mb": float(df.memory_usage(deep=True).sum() / 1024**2),
            "preview": df.head(10).to_dict('records')
        }
        
        return JSONResponse(content=info)
    
    except pd.errors.ParserError as e:
        raise HTTPException(400, f"Failed to parse file: {str(e)}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error processing file: {str(e)}")


@router.get("/health/{file_id}")
async def check_health(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Run comprehensive health check on uploaded data
    """
    try:
        df = data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found. Please upload data first.")
        
        # Run health check
        checker = DataHealthChecker()
        report = checker.analyze_full_health(df)
        
        # Convert numpy types to Python types for JSON serialization
        report_json = to_json_serializable(report)
        
        # Store report
        data_service.store_health_report(file_id, report_json)
        
        # Log to TrustAuditor
        metadata = data_service.get_file_metadata(file_id, current_user['id'])
        if metadata:
            auditor = audit_service.get_or_create_auditor(metadata['project_id'])
            # Assuming 'overall_health' is a good proxy for bias status here, 
            # or we can just log a general health check
            # Use .get() or already verified keys from DataHealthChecker
            quality_metrics = report_json.get('quality_metrics', {})
            status = report_json.get('status', 'OK')
            auditor.log_bias_check(file_id, quality_metrics, status)
        
        return JSONResponse(content=report_json)
    
    except Exception as e:
        raise HTTPException(500, f"Error checking health: {str(e)}")


@router.post("/clean/{file_id}")
async def clean_data(file_id: str, aggressive: bool = False, current_user: dict = Depends(get_current_active_user)):
    """
    Auto-clean data based on health check results
    """
    try:
        df = data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        # Clean data
        checker = DataHealthChecker()
        checker.analyze_full_health(df)  # Run analysis first
        cleaned_df = checker.auto_clean(df, aggressive=aggressive)
        
        # Store cleaned data
        # Use simple default_<user_id> as project for now, or fetch original
        cleaned_id = data_service.store_data(
            cleaned_df, 
            f"cleaned_{file_id}",
            project_id=f"default_{current_user['id']}", 
            user_id=current_user['id']
        )
        
        # Log to TrustAuditor
        auditor = audit_service.get_or_create_auditor(f"default_{current_user['id']}")
        auditor.log_data_cleaning(df, cleaned_df, checker.auto_fixes_applied)
        
        return JSONResponse(content={
            "cleaned_id": cleaned_id,
            "rows_before": int(len(df)),
            "rows_after": int(len(cleaned_df)),
            "columns_before": int(len(df.columns)),
            "columns_after": int(len(cleaned_df.columns)),
            "changes": checker.auto_fixes_applied
        })
    
    except Exception as e:
        raise HTTPException(500, f"Error cleaning data: {str(e)}")


@router.get("/columns/{file_id}")
async def get_columns(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get detailed column information
    """
    try:
        df = data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        columns_info = []
        for col in df.columns:
            col_info = {
                "name": str(col),
                "dtype": str(df[col].dtype),
                "non_null": int(df[col].notnull().sum()),
                "null": int(df[col].isnull().sum()),
                "unique": int(df[col].nunique()),
                "sample_values": df[col].dropna().head(3).tolist() if len(df[col].dropna()) > 0 else []
            }
            columns_info.append(col_info)
        
        return JSONResponse(content={"columns": columns_info})
    
    except Exception as e:
        raise HTTPException(500, f"Error getting columns: {str(e)}")


@router.get("/datasets/{project_id}")
async def list_datasets(project_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    List all datasets in a project
    """
    try:
        if project_id == "default":
            project_id = f"default_{current_user['id']}"
            
        datasets = data_service.list_datasets(project_id, user_id=current_user['id'])
        return JSONResponse(content={"datasets": datasets})
    except Exception as e:
        raise HTTPException(500, f"Error listing datasets: {str(e)}")


@router.get("/summary/{file_id}")
async def get_summary(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get statistical summary of data
    """
    try:
        df = data_service.get_data(file_id, user_id=current_user['id'])
        
        if df is None:
            raise HTTPException(404, "File not found")
        
        # Numeric summary
        numeric_df = df.select_dtypes(include=['number'])
        numeric_summary = {}
        
        if not numeric_df.empty:
            numeric_summary = numeric_df.describe().to_dict()
            # Convert to serializable format
            numeric_summary = to_json_serializable(numeric_summary)
        
        # Categorical summary
        cat_df = df.select_dtypes(include=['object'])
        categorical_summary = {}
        
        for col in cat_df.columns:
            categorical_summary[col] = {
                "unique_values": int(df[col].nunique()),
                "top_value": str(df[col].mode()[0]) if len(df[col].mode()) > 0 else None,
                "top_frequency": int(df[col].value_counts().iloc[0]) if len(df[col]) > 0 else 0
            }
        
        return JSONResponse(content={
            "numeric_summary": numeric_summary,
            "categorical_summary": categorical_summary
        })
    
    except Exception as e:
        raise HTTPException(500, f"Error getting summary: {str(e)}")



@router.get("/drift/{file_id}/{baseline_id}")
async def check_drift(file_id: str, baseline_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Detect statistical drift between current dataset and baseline
    """
    try:
        df_current = data_service.get_data(file_id, user_id=current_user['id'])
        df_baseline = data_service.get_data(baseline_id, user_id=current_user['id'])
        
        if df_current is None or df_baseline is None:
            raise HTTPException(404, "One or both files not found")
            
        monitor = DriftMonitor()
        monitor.set_baseline(df_baseline)
        drift_report = monitor.detect_drift(df_current)
        
        return JSONResponse(content=to_json_serializable(drift_report))
    except Exception as e:
        raise HTTPException(500, f"Error detecting drift: {str(e)}")


@router.get("/report/{file_id}")
async def download_report(file_id: str, format: str = 'markdown', current_user: dict = Depends(get_current_active_user)):
    """
    Generate and download a data quality report
    """
    try:
        health_report = data_service.get_health_report(file_id)
        if not health_report:
            df = data_service.get_data(file_id, user_id=current_user['id'])
            if df is None:
                raise HTTPException(404, "File not found")
            checker = DataHealthChecker()
            health_report = checker.analyze_full_health(df)
            data_service.store_health_report(file_id, health_report)
            
        generator = ReportGenerator()
        report_content = generator.generate_data_quality_report(health_report, output_format=format)
        
        media_type = "text/markdown" if format == 'markdown' else "text/html"
        filename = f"report_{file_id}.{ 'md' if format == 'markdown' else 'html' }"
        
        return Response(
            content=report_content,
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        raise HTTPException(500, f"Error generating report: {str(e)}")


@router.post("/validate/{file_id}/{schema_id}")
async def validate_schema(file_id: str, schema_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Validate dataset against a known schema from another dataset
    """
    try:
        df = data_service.get_data(file_id, user_id=current_user['id'])
        df_schema_source = data_service.get_data(schema_id, user_id=current_user['id'])
        
        if df is None or df_schema_source is None:
            raise HTTPException(404, "File(s) not found")
            
        validator = SchemaValidator()
        validator.infer_schema(df_schema_source)
        results = validator.validate(df)
        
        return JSONResponse(content=results)
    except Exception as e:
        raise HTTPException(500, f"Error validating schema: {str(e)}")

