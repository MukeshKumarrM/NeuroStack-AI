from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from database import get_db
from models.models import Project, ProjectType, User
from services.auth import get_current_user
import uuid

router = APIRouter()


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    type: ProjectType
    tags: List[str] = []


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None


def _project_dict(p: Project) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "type": p.type.value,
        "tags": p.tags or [],
        "is_archived": p.is_archived,
        "owner_id": p.owner_id,
        "created_at": str(p.created_at),
        "updated_at": str(p.updated_at) if p.updated_at else None,
        "dataset_count": len(p.datasets) if p.datasets else 0,
        "experiment_count": len(p.experiments) if p.experiments else 0,
        "model_count": len(p.models) if p.models else 0,
    }


@router.get("/")
def list_projects(
    archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    projects = (
        db.query(Project)
        .filter(Project.owner_id == current_user.id, Project.is_archived == archived)
        .order_by(Project.created_at.desc())
        .all()
    )
    return [_project_dict(p) for p in projects]


@router.post("/", status_code=201)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = Project(
        id=str(uuid.uuid4()),
        name=data.name,
        description=data.description,
        type=data.type,
        tags=data.tags,
        owner_id=current_user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_dict(project)


@router.get("/{project_id}")
def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    p = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return _project_dict(p)


@router.patch("/{project_id}")
def update_project(
    project_id: str,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    p = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    if data.name is not None:
        p.name = data.name
    if data.description is not None:
        p.description = data.description
    if data.tags is not None:
        p.tags = data.tags
    db.commit()
    db.refresh(p)
    return _project_dict(p)


@router.post("/{project_id}/archive")
def archive_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    p = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    p.is_archived = True
    db.commit()
    return {"message": "Project archived"}


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    p = db.query(Project).filter(Project.id == project_id, Project.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(p)
    db.commit()
