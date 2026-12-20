"""
Trust Score API Endpoints
"""

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent.parent))

from database.db_manager import db_manager
from src.core.trust_monitor import ContinuousTrustMonitor
from api.services.data_service import DataService
from api.services.model_service import ModelService
from api.services.project_service import project_service
from api.dependencies import get_current_active_user
from src.visualization.trust_visualizer import TrustVisualizer

router = APIRouter()

# In-memory storage for monitors (use Redis in production)
trust_monitors: Dict[str, ContinuousTrustMonitor] = {}


class TrustCalculationRequest(BaseModel):
    project_id: str
    file_id: Optional[str] = None
    model_id: Optional[str] = None
    user_feedback: Optional[List[Dict]] = None


def get_or_create_monitor(project_id: str) -> ContinuousTrustMonitor:
    """
    Get existing monitor or create new one (which loads history from disk)
    """
    if project_id not in trust_monitors:
        trust_monitors[project_id] = ContinuousTrustMonitor(project_id)
    return trust_monitors[project_id]


@router.post("/calculate")
async def calculate_trust_score(
    request: TrustCalculationRequest, 
    current_user: dict = Depends(get_current_active_user)
):
    """
    Calculate current trust score
    """
    try:
        # Verify access
        if not await project_service.verify_project_access(request.project_id, current_user['id']):
            raise HTTPException(403, "Access denied to this project")

        monitor = get_or_create_monitor(request.project_id)
        
        # Gather all metrics
        data_service = DataService()
        model_service = ModelService()
        
        health_report = None
        if request.file_id:
            # Verify the file belongs to this user before using its health report
            file_meta = await data_service.get_file_metadata(request.file_id, current_user['id'])
            if not file_meta:
                raise HTTPException(404, "File not found or access denied")
            health_report = await data_service.get_health_report(request.file_id, user_id=current_user['id'])
        
        model_metrics = None
        model_problem_type = None
        explanations = None
        
        if request.model_id:
            # get_model_info / get_model are scoped by user_id -> returns None if not owned
            model_info = await model_service.get_model_info(request.model_id, user_id=current_user['id'])
            if not model_info:
                raise HTTPException(404, "Model not found or access denied")
            model_metrics = model_info.get('performance')
            model_problem_type = model_info.get('problem_type')
            # Get explanations from model
            builder = await model_service.get_model(request.model_id, user_id=current_user['id'])
            if builder and hasattr(builder, 'explanations'):
                explanations = builder.explanations
        
        # User confidence comes from persisted expert ratings (M0-02). Ad-hoc
        # items in the request only count if they carry a numeric rating.
        ratings = await _project_feedback_ratings(request.project_id)
        ratings += [f for f in (request.user_feedback or []) if isinstance(f.get('rating'), (int, float))]

        if not health_report and not model_metrics and not explanations and not ratings:
            raise HTTPException(
                422,
                "No evidence to score: run a health check on the dataset and/or "
                "select a trained model first.",
            )

        # Calculate trust score
        trust_result = await monitor.calculate_current_trust(
            health_report=health_report,
            model_metrics=model_metrics,
            model_problem_type=model_problem_type,
            explanations=explanations,
            user_feedback=ratings or None
        )
        
        return JSONResponse(content=trust_result)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error calculating trust score: {str(e)}")


@router.get("/score/{project_id}")
async def get_current_trust_score(project_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Get current trust score for project
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")

        monitor = get_or_create_monitor(project_id)
        history = await monitor._get_history()
        
        if not history:
            # Return empty structure instead of 404 to define schema
            return JSONResponse(content={
                "overall_score": 0,
                "breakdown": {},
                "timestamp": None
            })
        
        return JSONResponse(content=history[-1])
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting trust score: {str(e)}")


@router.get("/trend/{project_id}")
async def get_trust_trend(project_id: str, days: int = 7, current_user: dict = Depends(get_current_active_user)):
    """
    Get trust score trend over time
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")

        monitor = get_or_create_monitor(project_id)
        trend = await monitor.get_trust_trend(days=days)
    
        return JSONResponse(content=trend)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting trust trend: {str(e)}")
    
    
@router.get("/alerts/{project_id}")
async def get_trust_alerts(project_id: str, unread_only: bool = False, current_user: dict = Depends(get_current_active_user)):
    """
    Get trust alerts
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")

        monitor = get_or_create_monitor(project_id)
        alerts = await monitor.get_alerts(unread_only=unread_only)
            
        return JSONResponse(content={"alerts": alerts})

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error getting alerts: {str(e)}")
    
    
@router.post("/alerts/{project_id}/{alert_id}/read")
async def mark_alert_read(project_id: str, alert_id: str, current_user: dict = Depends(get_current_active_user)):
    """
    Mark alert as read
    """
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, "Access denied")

        monitor = get_or_create_monitor(project_id)
        await monitor.mark_alert_read(alert_id)
            
        return JSONResponse(content={"status": "success"})

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error marking alert: {str(e)}")
    
    
class FeedbackRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=4000)
    # Optional free-form reference (e.g. a prediction or model id). Kept for
    # traceability only; it is not a foreign key.
    prediction_id: Optional[str] = Field(None, max_length=100)


async def _project_feedback_ratings(project_id: str) -> List[Dict]:
    """Stored expert ratings for a project, oldest first, in calculator format."""
    rows = await db_manager.fetch_all(
        "SELECT rating, created_at FROM project_feedback "
        "WHERE project_id = :pid ORDER BY created_at ASC",
        {"pid": project_id},
    )
    return [{"rating": int(r[0]), "timestamp": r[1].isoformat() if r[1] else None} for r in rows]


@router.post("/feedback/{project_id}")
async def submit_user_feedback(
    project_id: str,
    feedback: FeedbackRequest,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Record an expert rating (1-5) for the project's model.

    M0-02: this endpoint previously returned "Feedback recorded" and discarded
    the input. Ratings are now persisted and feed the user-confidence
    dimension of the trust calculation.
    """
    if not await project_service.verify_project_access(project_id, current_user['id']):
        raise HTTPException(403, "Access denied")

    await db_manager.execute_query(
        "INSERT INTO project_feedback (project_id, user_id, rating, comment, subject_ref) "
        "VALUES (:pid, :uid, :rating, :comment, :ref)",
        {
            "pid": project_id,
            "uid": current_user['id'],
            "rating": feedback.rating,
            "comment": feedback.comment,
            "ref": feedback.prediction_id,
        },
    )
    count = len(await _project_feedback_ratings(project_id))
    return JSONResponse(content={
        "status": "success",
        "message": "Feedback recorded",
        "ratings_recorded": count,
    })


@router.get('/visualization/dashboard/{project_id}')
async def get_trust_dashboard(project_id: str, current_user: dict = Depends(get_current_active_user)):
    try:
        if not await project_service.verify_project_access(project_id, current_user['id']):
            raise HTTPException(403, 'Access denied')
            
        monitor = get_or_create_monitor(project_id)
        
        history = await monitor._get_history()
        
        if not history:
             # Return empty/default dashboard data instead of 404
            return JSONResponse(content={
                "layout": {},
                "data": []
            })
            
        latest = history[-1]
        alerts = await monitor.get_alerts()
        fig = TrustVisualizer.create_comprehensive_dashboard(trust_score=latest['overall_score'], breakdown=latest['breakdown'], history=history, alerts=alerts)
        import json
        return JSONResponse(content=json.loads(fig.to_json()))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f'Error generating dashboard: {str(e)}')

