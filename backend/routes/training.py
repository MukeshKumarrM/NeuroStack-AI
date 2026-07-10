from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, Dict, Any
from database import get_db
from models.models import Experiment, TrainingStatus, ModelVersion, User, Project, Dataset
from services.auth import get_current_user
from datetime import datetime
import uuid
import logging
import io
import os

router = APIRouter()
logger = logging.getLogger(__name__)


class TrainingConfig(BaseModel):
    project_id: str
    dataset_id: str
    name: str
    algorithm: str
    hyperparameters: Dict[str, Any] = {}
    target_column: Optional[str] = None
    feature_columns: Optional[list] = None
    test_size: float = 0.2
    cv_folds: int = 5
    task_type: str = "classification"  # classification | regression


def _exp_dict(e: Experiment) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "project_id": e.project_id,
        "dataset_id": e.dataset_id,
        "algorithm": e.algorithm,
        "hyperparameters": e.hyperparameters or {},
        "status": e.status.value,
        "metrics": e.metrics or {},
        "training_logs": e.training_logs or [],
        "started_at": str(e.started_at) if e.started_at else None,
        "completed_at": str(e.completed_at) if e.completed_at else None,
        "created_at": str(e.created_at),
    }


def _run_real_training(experiment_id: str, config: dict, db: Session):
    """Run real ML training using ml/trainer.py against the actual dataset."""
    from ml.trainer import load_csv, preprocess, train_classifier, train_regressor, save_model
    from models.models import Dataset, Experiment, ModelVersion, TrainingStatus
    from config import settings

    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        return

    try:
        exp.status = TrainingStatus.running
        exp.started_at = datetime.utcnow()
        db.commit()

        # Load dataset
        dataset = db.query(Dataset).filter(Dataset.id == exp.dataset_id).first()
        if not dataset:
            raise ValueError("Dataset not found")

        # Try to load from MinIO, fall back to file path
        try:
            from storage.minio_client import get_minio_client
            minio = get_minio_client()
            response = minio.get_object(settings.MINIO_BUCKET, dataset.file_path)
            content = response.read()
            df = load_csv(content)
        except Exception:
            if os.path.exists(dataset.file_path):
                df = load_csv(dataset.file_path)
            else:
                raise ValueError("Cannot load dataset: file not accessible")

        hp = config.get("hyperparameters", {})
        target = config.get("target_column") or df.columns[-1]
        feature_cols = config.get("feature_columns")
        test_size = config.get("test_size", 0.2)
        task_type = config.get("task_type", "classification")
        algorithm = exp.algorithm

        X, y, feature_names = preprocess(df, target, feature_cols)

        logs = []
        if task_type == "regression":
            result = train_regressor(algorithm, X, y, hp, test_size)
        else:
            result = train_classifier(algorithm, X, y, hp, test_size)

        metrics = result["metrics"]
        metrics["n_samples"] = len(X)
        metrics["n_features"] = len(feature_names)
        metrics["feature_names"] = feature_names[:20]

        # Save model artifact
        model_dir = os.path.join(settings.MODEL_STORAGE_PATH, experiment_id)
        os.makedirs(model_dir, exist_ok=True)
        model_path = os.path.join(model_dir, f"model_{algorithm}.joblib")
        file_size = save_model({"model": result["model"], "scaler": result["scaler"],
                                "feature_names": feature_names, "target": target,
                                "task_type": task_type}, model_path)

        # Try upload to MinIO
        storage_path = f"models/{experiment_id}/model_{algorithm}.joblib"
        try:
            from storage.minio_client import get_minio_client
            minio = get_minio_client()
            minio.fput_object(settings.MINIO_BUCKET, storage_path, model_path)
        except Exception:
            storage_path = model_path  # Fall back to local path

        # Build epoch-style logs for UI compatibility
        for step, (k, v) in enumerate(metrics.items()):
            if isinstance(v, (int, float)):
                logs.append({"step": step + 1, "metric": k, "value": v,
                              "timestamp": datetime.utcnow().isoformat()})

        exp_fresh = db.query(Experiment).filter(Experiment.id == experiment_id).first()
        exp_fresh.status = TrainingStatus.completed
        exp_fresh.metrics = metrics
        exp_fresh.training_logs = logs
        exp_fresh.completed_at = datetime.utcnow()
        db.commit()

        # Register model version
        mv = ModelVersion(
            id=str(uuid.uuid4()),
            name=exp_fresh.name,
            version="1.0.0",
            project_id=exp_fresh.project_id,
            experiment_id=experiment_id,
            algorithm=algorithm,
            framework="sklearn",
            file_path=storage_path,
            file_size=file_size,
            accuracy=metrics.get("accuracy") or metrics.get("r2_score"),
            metrics=metrics,
            hyperparameters=hp,
            is_champion=False,
            tags=[task_type],
        )
        db.add(mv)
        db.commit()

    except Exception as e:
        logger.error(f"Training failed for experiment {experiment_id}: {e}", exc_info=True)
        exp_err = db.query(Experiment).filter(Experiment.id == experiment_id).first()
        if exp_err:
            exp_err.status = TrainingStatus.failed
            exp_err.metrics = {"error": str(e)}
            exp_err.completed_at = datetime.utcnow()
            db.commit()


@router.post("/start", status_code=201)
def start_training(
    config: TrainingConfig,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == config.project_id, Project.owner_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    dataset = db.query(Dataset).filter(Dataset.id == config.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    experiment = Experiment(
        id=str(uuid.uuid4()),
        name=config.name,
        project_id=config.project_id,
        dataset_id=config.dataset_id,
        algorithm=config.algorithm,
        hyperparameters=config.hyperparameters,
        status=TrainingStatus.pending,
        metrics={},
        training_logs=[],
    )
    db.add(experiment)
    db.commit()
    db.refresh(experiment)

    background_tasks.add_task(
        _run_real_training,
        experiment.id,
        config.model_dump(),
        db,
    )

    return _exp_dict(experiment)


@router.get("/{experiment_id}/status")
def get_training_status(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    return _exp_dict(exp)


@router.post("/{experiment_id}/cancel")
def cancel_training(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    if exp.status in (TrainingStatus.running, TrainingStatus.pending):
        exp.status = TrainingStatus.cancelled
        db.commit()
    return {"message": "Training cancelled"}
