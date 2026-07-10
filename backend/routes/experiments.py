from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional
from database import get_db
from models.models import Experiment, User
from services.auth import get_current_user

router = APIRouter()


def _exp_dict(e: Experiment) -> dict:
    return {
        "id": e.id, "name": e.name, "project_id": e.project_id,
        "dataset_id": e.dataset_id, "algorithm": e.algorithm,
        "hyperparameters": e.hyperparameters or {},
        "status": e.status.value, "metrics": e.metrics or {},
        "training_logs": e.training_logs or [],
        "started_at": str(e.started_at) if e.started_at else None,
        "completed_at": str(e.completed_at) if e.completed_at else None,
        "created_at": str(e.created_at),
    }


@router.get("/")
def list_experiments(
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Experiment)
    if project_id:
        q = q.filter(Experiment.project_id == project_id)
    return [_exp_dict(e) for e in q.order_by(Experiment.created_at.desc()).all()]


@router.get("/{experiment_id}")
def get_experiment(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from fastapi import HTTPException
    e = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return _exp_dict(e)


@router.delete("/{experiment_id}", status_code=204)
def delete_experiment(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from fastapi import HTTPException
    e = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not e:
        raise HTTPException(status_code=404, detail="Experiment not found")
    db.delete(e); db.commit()
