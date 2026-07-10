"""
ML Pipeline builder — define, store, run multi-step ML workflows.
Each pipeline is stored as a JSON DAG in the DB (using a new Pipeline model added inline).
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import Column, String, JSON, DateTime, Text, Boolean
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from database import get_db, Base
from models.models import User, Project
from services.auth import get_current_user
from sqlalchemy.sql import func
import uuid, logging
from datetime import datetime

router = APIRouter()
logger = logging.getLogger(__name__)


# ─── Inline Pipeline Model (avoids migration complexity) ─────────────────────

class Pipeline(Base):
    __tablename__ = "pipelines"
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    project_id = Column(String, nullable=False)
    owner_id = Column(String, nullable=False)
    stages = Column(JSON, default=list)       # list of stage dicts
    status = Column(String, default="idle")   # idle|running|completed|failed
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    last_run_metrics = Column(JSON, default=dict)
    run_count = Column(String, default="0")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# Create table if not exists
try:
    from database import engine
    Pipeline.__table__.create(bind=engine, checkfirst=True)
except Exception:
    pass


class PipelineStage(BaseModel):
    id: str
    name: str
    type: str  # dataset | preprocessing | training | evaluation | deployment
    config: Dict[str, Any] = {}
    depends_on: List[str] = []


class PipelineCreate(BaseModel):
    name: str
    description: Optional[str] = None
    project_id: str
    stages: List[Dict[str, Any]] = []


def _pipe_dict(p: Pipeline) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "project_id": p.project_id,
        "stages": p.stages or [],
        "status": p.status,
        "last_run_at": str(p.last_run_at) if p.last_run_at else None,
        "last_run_metrics": p.last_run_metrics or {},
        "run_count": p.run_count,
        "created_at": str(p.created_at),
    }


def _execute_pipeline(pipeline_id: str, db: Session):
    """Execute pipeline stages sequentially."""
    pipeline = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not pipeline:
        return

    pipeline.status = "running"
    pipeline.last_run_at = datetime.utcnow()
    db.commit()

    stage_results = {}
    try:
        for stage in (pipeline.stages or []):
            stage_type = stage.get("type")
            stage_id = stage.get("id")
            config = stage.get("config", {})

            if stage_type == "dataset":
                # Just load info, actual training does the loading
                stage_results[stage_id] = {"status": "completed", "rows": config.get("rows", "unknown")}

            elif stage_type == "preprocessing":
                stage_results[stage_id] = {"status": "completed", "transformations": list(config.keys())}

            elif stage_type == "training":
                # Run actual training if dataset_id and project_id provided
                dataset_id = config.get("dataset_id")
                project_id = config.get("project_id") or pipeline.project_id
                algorithm = config.get("algorithm", "random_forest")
                if dataset_id:
                    from routes.training import _run_real_training
                    exp_id = str(uuid.uuid4())
                    from models.models import Experiment, TrainingStatus
                    exp = Experiment(
                        id=exp_id,
                        name=f"{pipeline.name} — {stage.get('name', 'Training')}",
                        project_id=project_id,
                        dataset_id=dataset_id,
                        algorithm=algorithm,
                        hyperparameters=config.get("hyperparameters", {}),
                        status=TrainingStatus.pending,
                        metrics={},
                        training_logs=[],
                    )
                    db.add(exp)
                    db.commit()
                    _run_real_training(exp_id, config, db)
                    exp_result = db.query(Experiment).filter(Experiment.id == exp_id).first()
                    stage_results[stage_id] = {
                        "status": exp_result.status.value if exp_result else "unknown",
                        "experiment_id": exp_id,
                        "metrics": exp_result.metrics if exp_result else {},
                    }
                else:
                    stage_results[stage_id] = {"status": "skipped", "reason": "no dataset_id"}

            elif stage_type == "evaluation":
                training_stage_id = stage.get("depends_on", [None])[0]
                training_result = stage_results.get(training_stage_id, {})
                stage_results[stage_id] = {
                    "status": "completed",
                    "metrics": training_result.get("metrics", {}),
                }

            elif stage_type == "deployment":
                stage_results[stage_id] = {"status": "skipped", "reason": "auto-deploy disabled"}

        pipeline.status = "completed"
        pipeline.last_run_metrics = {"stages": stage_results, "completed_at": datetime.utcnow().isoformat()}
        pipeline.run_count = str(int(pipeline.run_count or "0") + 1)
        db.commit()

    except Exception as e:
        logger.error(f"Pipeline {pipeline_id} failed: {e}", exc_info=True)
        pipeline.status = "failed"
        pipeline.last_run_metrics = {"error": str(e), "stages": stage_results}
        db.commit()


@router.get("/")
def list_pipelines(
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Pipeline).filter(Pipeline.owner_id == current_user.id)
    if project_id:
        q = q.filter(Pipeline.project_id == project_id)
    return [_pipe_dict(p) for p in q.order_by(Pipeline.created_at.desc()).all()]


@router.post("/", status_code=201)
def create_pipeline(
    data: PipelineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pipeline = Pipeline(
        name=data.name,
        description=data.description,
        project_id=data.project_id,
        owner_id=current_user.id,
        stages=data.stages,
        status="idle",
        run_count="0",
    )
    db.add(pipeline)
    db.commit()
    db.refresh(pipeline)
    return _pipe_dict(pipeline)


@router.get("/{pipeline_id}")
def get_pipeline(
    pipeline_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    p = db.query(Pipeline).filter(Pipeline.id == pipeline_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return _pipe_dict(p)


@router.put("/{pipeline_id}")
def update_pipeline(
    pipeline_id: str,
    data: PipelineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    p = db.query(Pipeline).filter(Pipeline.id == pipeline_id, Pipeline.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    p.name = data.name
    p.description = data.description
    p.stages = data.stages
    db.commit()
    db.refresh(p)
    return _pipe_dict(p)


@router.post("/{pipeline_id}/run")
def run_pipeline(
    pipeline_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    p = db.query(Pipeline).filter(Pipeline.id == pipeline_id, Pipeline.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    if p.status == "running":
        raise HTTPException(status_code=409, detail="Pipeline already running")
    background_tasks.add_task(_execute_pipeline, pipeline_id, db)
    return {"message": "Pipeline started", "pipeline_id": pipeline_id}


@router.delete("/{pipeline_id}", status_code=204)
def delete_pipeline(
    pipeline_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    p = db.query(Pipeline).filter(Pipeline.id == pipeline_id, Pipeline.owner_id == current_user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    db.delete(p)
    db.commit()
