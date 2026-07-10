"""
Platform analytics — usage, model performance, deployment stats.
All data comes from real DB records.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from database import get_db
from models.models import (
    User, Project, Dataset, Experiment, ModelVersion,
    Deployment, DeploymentStatus, TrainingStatus, AuditLog
)
from services.auth import get_current_user
from datetime import datetime, timedelta

router = APIRouter()


@router.get("/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Top-level platform stats."""
    user_projects = db.query(Project).filter(Project.owner_id == current_user.id).all()
    proj_ids = [p.id for p in user_projects]

    total_experiments = db.query(Experiment).filter(
        Experiment.project_id.in_(proj_ids)
    ).count() if proj_ids else 0

    completed_experiments = db.query(Experiment).filter(
        Experiment.project_id.in_(proj_ids),
        Experiment.status == TrainingStatus.completed
    ).count() if proj_ids else 0

    total_models = db.query(ModelVersion).filter(
        ModelVersion.project_id.in_(proj_ids)
    ).count() if proj_ids else 0

    total_deployments = db.query(Deployment).filter(
        Deployment.project_id.in_(proj_ids)
    ).count() if proj_ids else 0

    running_deployments = db.query(Deployment).filter(
        Deployment.project_id.in_(proj_ids),
        Deployment.status == DeploymentStatus.running
    ).count() if proj_ids else 0

    total_requests = db.query(func.sum(Deployment.request_count)).filter(
        Deployment.project_id.in_(proj_ids)
    ).scalar() or 0

    total_datasets = db.query(Dataset).filter(
        Dataset.project_id.in_(proj_ids)
    ).count() if proj_ids else 0

    total_dataset_size = db.query(func.sum(Dataset.file_size)).filter(
        Dataset.project_id.in_(proj_ids)
    ).scalar() or 0

    return {
        "projects": len(user_projects),
        "datasets": total_datasets,
        "dataset_size_bytes": int(total_dataset_size),
        "experiments": total_experiments,
        "completed_experiments": completed_experiments,
        "success_rate": round(completed_experiments / total_experiments * 100, 1) if total_experiments else 0,
        "models": total_models,
        "deployments": total_deployments,
        "running_deployments": running_deployments,
        "total_api_requests": int(total_requests),
    }


@router.get("/experiments/timeline")
def experiments_timeline(
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Daily experiment count over the last N days."""
    since = datetime.utcnow() - timedelta(days=days)
    user_projects = db.query(Project).filter(Project.owner_id == current_user.id).all()
    proj_ids = [p.id for p in user_projects]

    if not proj_ids:
        return {"timeline": []}

    experiments = db.query(Experiment).filter(
        Experiment.project_id.in_(proj_ids),
        Experiment.created_at >= since,
    ).all()

    # Group by date
    daily: dict = {}
    for d in range(days):
        day = (since + timedelta(days=d)).strftime("%Y-%m-%d")
        daily[day] = {"date": day, "total": 0, "completed": 0, "failed": 0}

    for exp in experiments:
        day = exp.created_at.strftime("%Y-%m-%d")
        if day in daily:
            daily[day]["total"] += 1
            if exp.status == TrainingStatus.completed:
                daily[day]["completed"] += 1
            elif exp.status == TrainingStatus.failed:
                daily[day]["failed"] += 1

    return {"timeline": list(daily.values())}


@router.get("/models/accuracy-distribution")
def model_accuracy_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Distribution of model accuracy scores."""
    user_projects = db.query(Project).filter(Project.owner_id == current_user.id).all()
    proj_ids = [p.id for p in user_projects]

    if not proj_ids:
        return {"distribution": [], "avg_accuracy": 0}

    models = db.query(ModelVersion).filter(
        ModelVersion.project_id.in_(proj_ids),
        ModelVersion.accuracy.isnot(None)
    ).all()

    if not models:
        return {"distribution": [], "avg_accuracy": 0}

    # Bucket into 0.1 intervals
    buckets: dict = {f"{i/10:.1f}-{(i+1)/10:.1f}": 0 for i in range(10)}
    for m in models:
        if m.accuracy is not None:
            bucket_idx = min(int(m.accuracy * 10), 9)
            key = f"{bucket_idx/10:.1f}-{(bucket_idx+1)/10:.1f}"
            buckets[key] += 1

    avg_acc = sum(m.accuracy for m in models if m.accuracy) / len(models)

    return {
        "distribution": [{"range": k, "count": v} for k, v in buckets.items()],
        "avg_accuracy": round(avg_acc, 4),
        "total_models": len(models),
    }


@router.get("/deployments/usage")
def deployment_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Per-deployment API usage stats."""
    user_projects = db.query(Project).filter(Project.owner_id == current_user.id).all()
    proj_ids = [p.id for p in user_projects]

    if not proj_ids:
        return {"deployments": []}

    deployments = db.query(Deployment).filter(
        Deployment.project_id.in_(proj_ids)
    ).order_by(Deployment.request_count.desc()).limit(20).all()

    return {
        "deployments": [
            {
                "id": d.id,
                "name": d.name,
                "status": d.status.value,
                "request_count": d.request_count or 0,
                "avg_latency_ms": d.avg_latency_ms,
                "error_rate": d.error_rate or 0,
            }
            for d in deployments
        ]
    }


@router.get("/algorithms/usage")
def algorithm_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Which algorithms are used most."""
    user_projects = db.query(Project).filter(Project.owner_id == current_user.id).all()
    proj_ids = [p.id for p in user_projects]

    if not proj_ids:
        return {"algorithms": []}

    rows = db.query(
        Experiment.algorithm, func.count(Experiment.id).label("count")
    ).filter(
        Experiment.project_id.in_(proj_ids)
    ).group_by(Experiment.algorithm).order_by(func.count(Experiment.id).desc()).all()

    return {"algorithms": [{"algorithm": r.algorithm, "count": r.count} for r in rows]}
