from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models.models import ModelVersion, User
from services.auth import get_current_user

router = APIRouter()


def _model_dict(m: ModelVersion) -> dict:
    return {
        "id": m.id,
        "name": m.name,
        "version": m.version,
        "project_id": m.project_id,
        "experiment_id": m.experiment_id,
        "algorithm": m.algorithm,
        "framework": m.framework,
        "accuracy": m.accuracy,
        "metrics": m.metrics or {},
        "hyperparameters": m.hyperparameters or {},
        "is_champion": m.is_champion,
        "tags": m.tags or [],
        "file_size": m.file_size,
        "created_at": str(m.created_at),
    }


@router.get("/")
def list_models(
    project_id: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(ModelVersion)
    if project_id:
        q = q.filter(ModelVersion.project_id == project_id)
    return [_model_dict(m) for m in q.order_by(ModelVersion.created_at.desc()).all()]


@router.get("/{model_id}")
def get_model(
    model_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    m = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Model not found")
    return _model_dict(m)


@router.post("/{model_id}/champion")
def set_champion(
    model_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    m = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Model not found")
    db.query(ModelVersion).filter(ModelVersion.project_id == m.project_id).update({"is_champion": False})
    m.is_champion = True
    db.commit()
    return {"message": "Model set as champion"}


@router.delete("/{model_id}", status_code=204)
def delete_model(
    model_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    m = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Model not found")
    db.delete(m)
    db.commit()
