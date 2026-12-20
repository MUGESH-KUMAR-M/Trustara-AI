"""
Data upload and health check endpoints
"""

from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
import pandas as pd
import io
import json


from trustara_engine.data.health import DataHealthChecker
from app.config import get_settings
from app.services.data_service import DataService
from app.services.audit_service import audit_service
from trustara_engine.serialization import to_json_serializable
from trustara_engine.drift.ks import DriftMonitor
from trustara_engine.data.schema import SchemaValidator
from app.services.legacy.report_generator import ReportGenerator
from trustara_engine.data.benchmarks import load_dataset

from app.api.legacy.dependencies import get_current_active_user
from app.core.concurrency import run_cpu_bound
from fastapi import Depends, Form
from fastapi.responses import Response

# ... (imports)

router = APIRouter()
data_service = DataService()

MAX_UPLOAD_BYTES = get_settings().max_upload_bytes

@router.post("/load-benchmark/{dataset_name}")
async def load_benchmark(
    dataset_name: str,
    project_id: str = "default",
    current_user: dict = Depends(get_current_active_user)
):
    """
    Load a standard benchmark dataset and store it.
    """
    try:
        df, target, sensitive = load_dataset(dataset_name)
        
        if project_id == "default":
            project_id = f"default_{current_user['id']}"

        file_id = await data_service.store_data(
            df, 
            f"{dataset_name}_benchmark.csv", 
            project_id=project_id,
            user_id=current_user['id']
        )
        
        info = {
            "file_id": file_id,
            "filename": f"{dataset_name}_benchmark.csv",
            "file_type": "CSV",
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": df.columns.tolist(),
            "dtypes": {str(k): str(v) for k, v in df.dtypes.to_dict().items()},
            "memory_mb": float(df.memory_usage(deep=True).sum() / 1024**2),
            "preview": df.head(10).to_dict('records')
        }
        
        return JSONResponse(content=info)
    except ValueError as ve:
        raise HTTPException(400, str(ve))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error loading benchmark: {str(e)}")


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
        
        # Validate file size BEFORE loading it into memory (M0-06).
        # Starlette has already spooled the multipart body to a temp file;
        # `file.size` is known, so oversized files are rejected without ever
        # being read into RAM. The chunked read is a second guard for clients
        # that misreport sizes.
        if file.size is not None and file.size > MAX_UPLOAD_BYTES:
            raise HTTPException(413, f"File size exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)}MB limit")
        buffer = io.BytesIO()
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            buffer.write(chunk)
            if buffer.tell() > MAX_UPLOAD_BYTES:
                raise HTTPException(413, f"File size exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)}MB limit")
        contents = buffer.getvalue()
        del buffer
        
        # Common sentinel / placeholder strings that represent missing data
        # Only unambiguous placeholders. Lower-case words such as "none" or
        # "na" and dashes are real category values in many datasets (German
        # Credit's other_parties="none" means "no co-applicant"); treating
        # them as missing invented 90% missingness on clean benchmark data.
        # pandas' defaults (keep_default_na) already cover NaN/NULL/N/A/None.
        SENTINEL_NA = ['?', 'Null']

        # Read file based on extension
        try:
            if file_ext == '.csv':
                df = pd.read_csv(io.BytesIO(contents), na_values=SENTINEL_NA, keep_default_na=True)
            elif file_ext in ['.xlsx', '.xls']:
                df = pd.read_excel(io.BytesIO(contents),
                                   engine='openpyxl' if file_ext == '.xlsx' else None,
                                   na_values=SENTINEL_NA, keep_default_na=True)
            else:
                raise HTTPException(400, f"Unsupported file extension: {file_ext}")
        except HTTPException:
            raise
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
            file_id = await data_service.store_data(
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
            "preview": json.loads(df.head(10).to_json(orient='records', date_format='iso'))
        }
        
        return JSONResponse(content=info)
    
    except pd.errors.ParserError as e:
        raise HTTPException(400, f"Failed to parse file: {str(e)}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error processing file: {str(e)}")


@router.get("/health/{file_id}")
async def check_health(
    file_id: str,
    force: bool = False,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Run comprehensive health check on uploaded data.
    Returns cached report unless force=true.
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])

        if df is None:
            raise HTTPException(404, "File not found. Please upload data first.")

        # ── Serve cached result if available and not forced ──────────────────
        if not force:
            cached = await data_service.get_health_report(file_id, user_id=current_user['id'])
            if cached:
                return JSONResponse(content=cached)

        # ── Full analysis ──────────────────────────────────────────────
        checker = DataHealthChecker()
        report = await run_cpu_bound(checker.analyze_full_health, df)
        report_json = to_json_serializable(report)

        # Persist so next call is instant
        await data_service.store_health_report(file_id, report_json)

        # Audit
        metadata = await data_service.get_file_metadata(file_id, current_user['id'])
        if metadata:
            auditor = audit_service.get_or_create_auditor(metadata['project_id'])
            quality_metrics = report_json.get('quality_metrics', {})
            status = report_json.get('status', 'OK')
            auditor.log_bias_check(file_id, quality_metrics, status)

        return JSONResponse(content=report_json)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error checking health: {str(e)}")


@router.post("/clean/{file_id}")
async def clean_data(file_id: str, aggressive: bool = False, current_user: dict = Depends(get_current_active_user)):
    """
    Auto-clean data based on health check results.
    Saves the cleaned file under the original uploaded filename,
    in the same project as the source file.
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])

        if df is None:
            raise HTTPException(404, "File not found")

        # ── Resolve original filename + project ─────────────────────────────
        meta = await data_service.get_file_metadata(file_id, current_user['id'])
        original_filename = (meta or {}).get('filename', f"{file_id}.csv")
        project_id = (meta or {}).get('project_id') or f"default_{current_user['id']}"

        # Keep the exact original filename — no prefix added
        clean_type = 'aggressive' if aggressive else 'conservative'
        clean_filename = original_filename

        # ── Run cleaning ─────────────────────────────────────────────────────
        checker = DataHealthChecker()

        def _analyse_and_clean():
            # analyze_full_health must populate internal state before auto_clean,
            # so both run together on one worker thread.
            checker.analyze_full_health(df)
            return checker.auto_clean(df, aggressive=aggressive)

        cleaned_df = await run_cpu_bound(_analyse_and_clean)

        # ── Persist with meaningful name in the original project ─────────────
        cleaned_id = await data_service.store_data(
            cleaned_df,
            clean_filename,
            project_id=project_id,
            user_id=current_user['id'],
            is_cleaned=True,
            clean_type=clean_type,
            parent_file_id=file_id,
            cleaning_details=checker.auto_fixes_applied
        )

        # ── Audit ────────────────────────────────────────────────────────────
        auditor = audit_service.get_or_create_auditor(project_id)
        auditor.log_data_cleaning(df, cleaned_df, checker.auto_fixes_applied)

        return JSONResponse(content={
            "cleaned_id": cleaned_id,
            "clean_type": clean_type,
            "clean_filename": clean_filename,
            "rows_before": int(len(df)),
            "rows_after": int(len(cleaned_df)),
            "columns_before": int(len(df.columns)),
            "columns_after": int(len(cleaned_df.columns)),
            "changes": checker.auto_fixes_applied
        })

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error cleaning data: {str(e)}")


@router.get("/columns/{file_id}")
async def get_columns(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get detailed column information
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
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
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting columns: {str(e)}")


@router.get("/datasets/{project_id}")
async def list_datasets(
    project_id: str, 
    cleaned_only: bool = False,
    current_user: dict = Depends(get_current_active_user)
):
    """
    List all datasets in a project. Use project_id='all' to return every dataset
    belonging to the current user regardless of project.
    """
    try:
        if project_id == "all":
            datasets = await data_service.list_all_datasets(user_id=current_user['id'])
        else:
            if project_id == "default":
                project_id = f"default_{current_user['id']}"
            datasets = await data_service.list_datasets(project_id, user_id=current_user['id'])
            
        if cleaned_only:
            datasets = [d for d in datasets if d.get('is_cleaned', False)]
            
        return JSONResponse(content={"datasets": datasets})
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error listing datasets: {str(e)}")


@router.get("/summary/{file_id}")
async def get_summary(file_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get statistical summary of data
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        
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
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting summary: {str(e)}")



@router.get("/drift/{file_id}/{baseline_id}")
async def check_drift(file_id: str, baseline_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Detect statistical drift between current dataset and baseline
    """
    try:
        df_current = await data_service.get_data(file_id, user_id=current_user['id'])
        df_baseline = await data_service.get_data(baseline_id, user_id=current_user['id'])
        
        if df_current is None or df_baseline is None:
            raise HTTPException(404, "One or both files not found")
            
        monitor = DriftMonitor()
        monitor.set_baseline(df_baseline)
        threshold = 0.05
        per_column = await run_cpu_bound(monitor.detect_drift, df_current, threshold)
        drifted = sorted(c for c, r in per_column.items() if r["drift_detected"])

        return JSONResponse(content=to_json_serializable({
            "test": "Two-sample Kolmogorov-Smirnov on numeric columns",
            "threshold_p_value": threshold,
            "drift_detected": bool(drifted),
            "drifted_columns": drifted,
            "columns_compared": len(per_column),
            # KS statistic in [0, 1] per column (0 = identical distributions)
            "features": {c: r["statistic"] for c, r in per_column.items()},
            "details": per_column,
        }))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error detecting drift: {str(e)}")


@router.get("/report/{file_id}")
async def download_report(file_id: str, format: str = 'markdown', current_user: dict = Depends(get_current_active_user)):
    """
    Generate and download a data quality report
    """
    try:
        # Ownership must be checked BEFORE the cache. Reading the cached
        # report first meant any authenticated user could download another
        # tenant's report for any file_id whose health check had already run.
        if not await data_service.get_file_metadata(file_id, current_user['id']):
            raise HTTPException(404, "File not found")

        health_report = await data_service.get_health_report(file_id, user_id=current_user['id'])
        if not health_report:
            df = await data_service.get_data(file_id, user_id=current_user['id'])
            if df is None:
                raise HTTPException(404, "File not found")
            
            checker = DataHealthChecker()
            health_report = await run_cpu_bound(checker.analyze_full_health, df)
            await data_service.store_health_report(file_id, health_report)
            
        generator = ReportGenerator()
        report_content = generator.generate_data_quality_report(health_report, output_format=format)
        
        media_type = "text/markdown" if format == 'markdown' else "text/html"
        filename = f"report_{file_id}.{ 'md' if format == 'markdown' else 'html' }"
        
        return Response(
            content=report_content,
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error generating report: {str(e)}")


@router.get("/download/{file_id}")
async def download_dataset(
    file_id: str,
    fmt: str = "csv",
    current_user: dict = Depends(get_current_active_user)
):
    """
    Download the dataset (raw or cleaned) as CSV or XLSX.
    Use ?fmt=csv  (default) or ?fmt=xlsx
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        if df is None:
            raise HTTPException(404, "File not found")

        fmt = fmt.lower().strip()
        if fmt not in ("csv", "xlsx"):
            raise HTTPException(400, "fmt must be 'csv' or 'xlsx'")

        buf = io.BytesIO()
        if fmt == "csv":
            csv_bytes = df.to_csv(index=False).encode("utf-8")
            buf.write(csv_bytes)
            buf.seek(0)
            return Response(
                content=buf.read(),
                media_type="text/csv",
                headers={
                    "Content-Disposition": f'attachment; filename="dataset_{file_id}.csv"'
                }
            )
        else:
            df.to_excel(buf, index=False, engine="openpyxl")
            buf.seek(0)
            return Response(
                content=buf.read(),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={
                    "Content-Disposition": f'attachment; filename="dataset_{file_id}.xlsx"'
                }
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error downloading dataset: {str(e)}")


@router.post("/validate/{file_id}/{schema_id}")
async def validate_schema(file_id: str, schema_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Validate dataset against a known schema from another dataset
    """
    try:
        df = await data_service.get_data(file_id, user_id=current_user['id'])
        df_schema_source = await data_service.get_data(schema_id, user_id=current_user['id'])
        
        if df is None or df_schema_source is None:
            raise HTTPException(404, "File(s) not found")
            
        validator = SchemaValidator()
        validator.infer_schema(df_schema_source)
        results = validator.validate(df)
        
        return JSONResponse(content=results)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error validating schema: {str(e)}")

