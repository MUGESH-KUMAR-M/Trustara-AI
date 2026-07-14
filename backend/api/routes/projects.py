from fastapi import APIRouter, Depends, HTTPException
from typing import List
from api.dependencies import get_current_active_user
from api.services.project_service import project_service

router = APIRouter()

@router.get("/")
async def list_projects(current_user: dict = Depends(get_current_active_user)):
    """List all projects for the current user"""
    return await project_service.list_user_projects(current_user["id"])

@router.post("/")
async def create_project(
    name: str, 
    description: str = None, 
    current_user: dict = Depends(get_current_active_user)
):
    """Create a new project with a unique UUID"""
    import uuid
    project_id = str(uuid.uuid4())
    success = await project_service.ensure_project(
        project_id=project_id,
        user_id=current_user["id"],
        name=name,
        description=description
    )
    if not success:
        raise HTTPException(status_code=500, detail="Failed to create project")
    return {"project_id": project_id, "name": name, "description": description}
