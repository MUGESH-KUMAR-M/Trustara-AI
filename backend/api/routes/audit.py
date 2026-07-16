"""
Audit trail endpoints
"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.trust_auditor import TrustAuditor
from api.services.audit_service import audit_service
from api.services.project_service import project_service
from api.dependencies import get_current_active_user

router = APIRouter()


@router.get("/report/{project_id}")
async def get_audit_report(project_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get comprehensive audit report for project
    """
    try:
        # Verify access
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied to this project")

        auditor = audit_service.get_or_create_auditor(project_id)
        
        report = auditor.generate_audit_report()
        
        # Convert to JSON serializable
        report_json = convert_audit_to_serializable(report)
        
        return JSONResponse(content=report_json)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error generating report: {str(e)}")


@router.get("/timeline/{project_id}")
async def get_timeline(project_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get project timeline of all events
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")
            
        auditor = audit_service.get_or_create_auditor(project_id)
        
        report = auditor.generate_audit_report()
        timeline = report.get("timeline", [])
        
        return JSONResponse(content={"timeline": timeline})
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting timeline: {str(e)}")


@router.get("/compliance/{project_id}")
async def get_compliance_status(project_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get compliance status for project
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")
        
        auditor = audit_service.get_or_create_auditor(project_id)
        
        report = auditor.generate_audit_report()
        compliance = report.get("compliance", {})
        
        return JSONResponse(content=compliance)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting compliance status: {str(e)}")


@router.get("/lineage/data/{project_id}/{data_hash}")
async def get_data_lineage(project_id: str, data_hash: str, current_user: dict = Depends(get_current_active_user)):
    """
    Trace data lineage
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")
        
        auditor = audit_service.get_or_create_auditor(project_id)
        
        lineage = auditor.get_data_lineage(data_hash)
        
        return JSONResponse(content=lineage)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error tracing data lineage: {str(e)}")


@router.get("/lineage/model/{project_id}/{model_hash}")
async def get_model_lineage(project_id: str, model_hash: str, current_user: dict = Depends(get_current_active_user)):
    """
    Trace model lineage
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")
        
        auditor = audit_service.get_or_create_auditor(project_id)
        
        lineage = auditor.get_model_lineage(model_hash)
        
        return JSONResponse(content=lineage)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error tracing model lineage: {str(e)}")


def convert_audit_to_serializable(obj):
    """Convert audit report to JSON serializable format"""
    import numpy as np
    
    if isinstance(obj, dict):
        return {k: convert_audit_to_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_audit_to_serializable(item) for item in obj]
    elif isinstance(obj, (np.integer, np.int64)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    else:
        return obj