"""MARVIS Developer Workspace API"""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.auth.security import verify_session
from backend.core.config import settings
from backend.database.database import get_db
from backend.database.models import ProjectInfo


router = APIRouter()


def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Get current authenticated user"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    session = verify_session(db, token)
    if not session:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return session.owner_id


class CreateProjectRequest(BaseModel):
    name: str
    description: str
    language: str
    framework: str | None = None


@router.get("/projects")
async def list_projects(
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all projects"""
    projects = db.query(ProjectInfo).order_by(
        ProjectInfo.updated_at.desc()
    ).all()
    
    return {
        "projects": [
            {
                "id": proj.id,
                "name": proj.name,
                "path": proj.path,
                "language": proj.language,
                "framework": proj.framework,
                "status": proj.status,
                "created_at": proj.created_at.isoformat(),
                "updated_at": proj.updated_at.isoformat()
            }
            for proj in projects
        ]
    }


@router.post("/projects")
async def create_project(
    request: CreateProjectRequest,
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new project"""
    project_id = str(uuid.uuid4())
    project_path = settings.PROJECTS_PATH / project_id
    project_path.mkdir(parents=True, exist_ok=True)
    
    # Create project record
    project = ProjectInfo(
        id=project_id,
        name=request.name,
        path=str(project_path),
        language=request.language,
        framework=request.framework,
        plan={"description": request.description}
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    
    return {
        "id": project.id,
        "name": project.name,
        "path": project.path,
        "language": project.language
    }


@router.get("/projects/{project_id}")
async def get_project(
    project_id: str,
    current_user: int = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get project details"""
    project = db.query(ProjectInfo).filter(
        ProjectInfo.id == project_id
    ).first()
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return {
        "id": project.id,
        "name": project.name,
        "path": project.path,
        "language": project.language,
        "framework": project.framework,
        "plan": project.plan,
        "status": project.status
    }
