"""Background training tasks dispatched by the API."""
import logging
from celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="tasks.training.run_experiment")
def run_experiment(self, experiment_id: str, dataset_path: str, config: dict):
    """
    Run a full ML training experiment.
    Updates experiment status in DB as it progresses.
    """
    from database import SessionLocal
    from models.models import Experiment, TrainingStatus
    from ml.trainer import train_model
    from datetime import datetime

    db = SessionLocal()
    try:
        exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
        if not exp:
            logger.error(f"Experiment {experiment_id} not found")
            return

        exp.status = TrainingStatus.running
        exp.started_at = datetime.utcnow()
        db.commit()

        self.update_state(state="PROGRESS", meta={"status": "running", "experiment_id": experiment_id})

        metrics = train_model(
            dataset_path=dataset_path,
            algorithm=exp.algorithm,
            hyperparameters=exp.hyperparameters or {},
            task_type=config.get("task_type", "classification"),
        )

        exp.metrics = metrics
        exp.status = TrainingStatus.completed
        exp.completed_at = datetime.utcnow()
        db.commit()

        logger.info(f"Experiment {experiment_id} completed: {metrics}")
        return {"status": "completed", "metrics": metrics}

    except Exception as exc:
        logger.error(f"Experiment {experiment_id} failed: {exc}")
        if exp:
            exp.status = TrainingStatus.failed
            exp.metrics = {"error": str(exc)}
            db.commit()
        raise self.retry(exc=exc, countdown=10, max_retries=0)
    finally:
        db.close()
