from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from database import get_db
from models.models import Deployment, DeploymentStatus, ModelVersion, User
from services.auth import get_current_user
import uuid, secrets

router = APIRouter()


class DeployRequest(BaseModel):
    name: str
    project_id: str
    model_id: str
    config: dict = {}


def _dep_dict(d: Deployment) -> dict:
    return {
        "id": d.id, "name": d.name, "project_id": d.project_id,
        "model_id": d.model_id, "status": d.status.value,
        "endpoint_url": d.endpoint_url,
        "api_key": d.api_key[:12] + "••••" if d.api_key else None,
        "request_count": d.request_count, "avg_latency_ms": d.avg_latency_ms,
        "error_rate": d.error_rate, "config": d.config or {},
        "created_at": str(d.created_at),
    }


@router.get("/")
def list_deployments(project_id: Optional[str] = None, db: Session = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    q = db.query(Deployment)
    if project_id:
        q = q.filter(Deployment.project_id == project_id)
    return [_dep_dict(d) for d in q.order_by(Deployment.created_at.desc()).all()]


@router.post("/", status_code=201)
def deploy_model(data: DeployRequest, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    model = db.query(ModelVersion).filter(ModelVersion.id == data.model_id).first()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    api_key = "ns_live_" + secrets.token_urlsafe(32)
    dep = Deployment(
        id=str(uuid.uuid4()), name=data.name, project_id=data.project_id,
        model_id=data.model_id, status=DeploymentStatus.running,
        endpoint_url=f"https://api.neurostack.ai/v1/{data.name.lower().replace(' ', '-')}",
        api_key=api_key, request_count=0, error_rate=0.0, config=data.config,
    )
    db.add(dep); db.commit(); db.refresh(dep)
    return _dep_dict(dep)


@router.get("/{deployment_id}")
def get_deployment(deployment_id: str, db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    d = db.query(Deployment).filter(Deployment.id == deployment_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return _dep_dict(d)


@router.post("/{deployment_id}/stop")
def stop_deployment(deployment_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    d = db.query(Deployment).filter(Deployment.id == deployment_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Deployment not found")
    d.status = DeploymentStatus.stopped; db.commit()
    return {"message": "Deployment stopped"}


@router.post("/{deployment_id}/restart")
def restart_deployment(deployment_id: str, db: Session = Depends(get_db),
                       current_user: User = Depends(get_current_user)):
    d = db.query(Deployment).filter(Deployment.id == deployment_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Deployment not found")
    d.status = DeploymentStatus.running; db.commit()
    return {"message": "Deployment restarted"}


@router.delete("/{deployment_id}", status_code=204)
def delete_deployment(deployment_id: str, db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    d = db.query(Deployment).filter(Deployment.id == deployment_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Deployment not found")
    db.delete(d); db.commit()


@router.post("/{deployment_id}/predict")
def predict(deployment_id: str, body: dict, db: Session = Depends(get_db)):
    import time, os
    d = db.query(Deployment).filter(
        Deployment.id == deployment_id, Deployment.status == DeploymentStatus.running
    ).first()
    if not d:
        raise HTTPException(status_code=404, detail="Deployment not found or not running")

    t0 = time.time()
    prediction = None
    probability = None
    error = None

    model_version = db.query(ModelVersion).filter(ModelVersion.id == d.model_id).first()
    if model_version and model_version.file_path:
        try:
            from ml.trainer import load_model
            import numpy as np

            # Try MinIO first, then local path
            model_path = model_version.file_path
            if not os.path.exists(model_path):
                try:
                    from storage.minio_client import get_minio_client
                    from config import settings
                    import tempfile
                    minio = get_minio_client()
                    with tempfile.NamedTemporaryFile(suffix=".joblib", delete=False) as f:
                        minio.fget_object(settings.MINIO_BUCKET, model_path, f.name)
                        model_path = f.name
                except Exception:
                    model_path = None

            if model_path and os.path.exists(model_path):
                artifact = load_model(model_path)
                model = artifact.get("model") if isinstance(artifact, dict) else artifact
                scaler = artifact.get("scaler") if isinstance(artifact, dict) else None

                features = body.get("features") or body.get("data") or body.get("input")
                if features is not None:
                    X = np.array(features if isinstance(features[0], list) else [features])
                    if scaler is not None:
                        X = scaler.transform(X)
                    preds = model.predict(X)
                    prediction = preds[0] if hasattr(preds[0], "item") else preds[0]
                    if hasattr(prediction, "item"):
                        prediction = prediction.item()
                    if hasattr(model, "predict_proba"):
                        probs = model.predict_proba(X)[0]
                        probability = float(max(probs))
        except Exception as e:
            error = str(e)

    latency = round((time.time() - t0) * 1000, 1)
    d.request_count = (d.request_count or 0) + 1
    d.avg_latency_ms = latency
    if error:
        d.error_rate = min(1.0, (d.error_rate or 0) + 0.01)
    db.commit()

    resp = {"latency_ms": latency, "model": d.name, "deployment_id": deployment_id}
    if prediction is not None:
        resp["prediction"] = prediction
        if probability is not None:
            resp["probability"] = round(probability, 4)
    elif error:
        resp["error"] = error
        resp["message"] = "Model inference failed. Ensure features match training schema."
    else:
        resp["message"] = "No input features provided. Send {\"features\": [[val1, val2, ...]]}"
    return resp
