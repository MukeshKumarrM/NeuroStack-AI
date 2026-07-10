"""
AutoML — hyperparameter optimization using Optuna.
Runs trials in a background thread, stores best params in DB.
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, Dict, Any
from database import get_db
from models.models import Experiment, Dataset, ModelVersion, TrainingStatus, User, Project
from services.auth import get_current_user
import uuid
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

# In-memory store for active Optuna studies (keyed by study_id)
_STUDIES: dict = {}


class AutoMLRequest(BaseModel):
    project_id: str
    dataset_id: str
    name: str
    task_type: str = "classification"
    target_column: Optional[str] = None
    n_trials: int = 20
    timeout_seconds: int = 300
    algorithms: list = ["random_forest", "xgboost", "logistic_regression"]


def _run_optuna(study_id: str, exp_id: str, config: dict, db: Session):
    """Run Optuna hyperparameter search and update experiment."""
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)

    from ml.trainer import load_csv, preprocess, train_classifier, train_regressor
    import os, io

    exp = db.query(Experiment).filter(Experiment.id == exp_id).first()
    if not exp:
        return

    exp.status = TrainingStatus.running
    from datetime import datetime
    exp.started_at = datetime.utcnow()
    db.commit()

    try:
        dataset = db.query(Dataset).filter(Dataset.id == config["dataset_id"]).first()
        if not dataset:
            raise ValueError("Dataset not found")

        # Load dataset
        content = None
        if os.path.exists(dataset.file_path):
            df = load_csv(dataset.file_path)
        else:
            try:
                from storage.minio_client import get_minio_client
                from config import settings
                mc = get_minio_client()
                resp = mc.get_object(settings.MINIO_BUCKET, dataset.file_path)
                content = resp.read()
                df = load_csv(content)
            except Exception:
                raise ValueError("Cannot load dataset")

        target = config.get("target_column") or df.columns[-1]
        X, y, feature_names = preprocess(df, target)
        task_type = config.get("task_type", "classification")
        algorithms = config.get("algorithms", ["random_forest", "xgboost"])

        best_score = -1.0
        best_params = {}
        best_algo = algorithms[0]
        all_trials = []

        def objective(trial):
            nonlocal best_score, best_params, best_algo
            algo = trial.suggest_categorical("algorithm", algorithms)
            hp = {}

            if algo in ("random_forest", "random_forest_regressor"):
                hp["n_estimators"] = trial.suggest_int("n_estimators", 50, 300)
                hp["max_depth"] = trial.suggest_int("max_depth", 3, 15)
            elif algo in ("xgboost", "xgboost_regressor"):
                hp["n_estimators"] = trial.suggest_int("n_estimators", 50, 300)
                hp["learning_rate"] = trial.suggest_float("learning_rate", 0.01, 0.3, log=True)
                hp["max_depth"] = trial.suggest_int("max_depth", 3, 10)
            elif algo == "logistic_regression":
                hp["C"] = trial.suggest_float("C", 0.001, 100.0, log=True)
            elif algo == "svm":
                hp["C"] = trial.suggest_float("C", 0.01, 100.0, log=True)

            if task_type == "regression":
                result = train_regressor(algo, X, y, hp, test_size=0.2)
                score = result["metrics"].get("r2_score", 0.0)
            else:
                result = train_classifier(algo, X, y, hp, test_size=0.2)
                score = result["metrics"].get("accuracy", 0.0)

            if score > best_score:
                best_score = score
                best_params = {**hp, "algorithm": algo}
                best_algo = algo

            all_trials.append({
                "trial": trial.number,
                "score": round(score, 4),
                "algorithm": algo,
                "params": hp,
            })
            return score

        study = optuna.create_study(
            direction="maximize",
            study_name=study_id,
        )
        _STUDIES[study_id] = study

        study.optimize(
            objective,
            n_trials=config.get("n_trials", 20),
            timeout=config.get("timeout_seconds", 300),
            show_progress_bar=False,
        )

        # Train final model with best params
        if task_type == "regression":
            final = train_regressor(best_algo, X, y, best_params, test_size=0.2)
        else:
            final = train_classifier(best_algo, X, y, best_params, test_size=0.2)

        # Save best model
        from ml.trainer import save_model
        from config import settings
        model_dir = os.path.join(settings.MODEL_STORAGE_PATH, exp_id)
        os.makedirs(model_dir, exist_ok=True)
        model_path = os.path.join(model_dir, f"automl_best_{best_algo}.joblib")
        file_size = save_model({
            "model": final["model"], "scaler": final["scaler"],
            "feature_names": feature_names, "target": target,
            "task_type": task_type,
        }, model_path)

        exp_fresh = db.query(Experiment).filter(Experiment.id == exp_id).first()
        exp_fresh.status = TrainingStatus.completed
        exp_fresh.completed_at = datetime.utcnow()
        exp_fresh.metrics = {
            **final["metrics"],
            "n_trials": len(all_trials),
            "best_algorithm": best_algo,
            "best_params": best_params,
        }
        exp_fresh.training_logs = all_trials[:50]  # Keep top 50 trials
        db.commit()

        # Register model version
        mv = ModelVersion(
            id=str(uuid.uuid4()),
            name=f"AutoML: {exp_fresh.name}",
            version="1.0.0",
            project_id=exp_fresh.project_id,
            experiment_id=exp_id,
            algorithm=best_algo,
            framework="sklearn+optuna",
            file_path=model_path,
            file_size=file_size,
            accuracy=best_score,
            metrics=exp_fresh.metrics,
            hyperparameters=best_params,
            tags=["automl"],
        )
        db.add(mv)
        db.commit()

    except Exception as e:
        logger.error(f"AutoML failed: {e}", exc_info=True)
        exp_err = db.query(Experiment).filter(Experiment.id == exp_id).first()
        if exp_err:
            exp_err.status = TrainingStatus.failed
            exp_err.metrics = {"error": str(e)}
            from datetime import datetime
            exp_err.completed_at = datetime.utcnow()
            db.commit()
    finally:
        _STUDIES.pop(study_id, None)


@router.post("/run", status_code=201)
def run_automl(
    config: AutoMLRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == config.project_id, Project.owner_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    study_id = f"study_{str(uuid.uuid4())[:8]}"
    exp = Experiment(
        id=str(uuid.uuid4()),
        name=config.name,
        project_id=config.project_id,
        dataset_id=config.dataset_id,
        algorithm=f"automl[{','.join(config.algorithms)}]",
        hyperparameters={"n_trials": config.n_trials, "algorithms": config.algorithms},
        status=TrainingStatus.pending,
        metrics={},
        training_logs=[],
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)

    background_tasks.add_task(_run_optuna, study_id, exp.id, config.model_dump(), db)

    return {
        "experiment_id": exp.id,
        "study_id": study_id,
        "status": "pending",
        "message": f"AutoML started with {config.n_trials} trials across {len(config.algorithms)} algorithms.",
    }


@router.get("/status/{experiment_id}")
def automl_status(
    experiment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")

    trials = exp.training_logs or []
    best = max(trials, key=lambda t: t.get("score", 0)) if trials else None

    return {
        "id": exp.id,
        "name": exp.name,
        "status": exp.status.value,
        "n_trials_completed": len(trials),
        "best_trial": best,
        "metrics": exp.metrics or {},
        "started_at": str(exp.started_at) if exp.started_at else None,
        "completed_at": str(exp.completed_at) if exp.completed_at else None,
    }
