"""
WebSocket endpoint for real-time training progress streaming.
Polls experiment status every 2s and pushes updates to connected clients.
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from database import SessionLocal
from models.models import Experiment, TrainingStatus
import asyncio
import json
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


@router.websocket("/training/{experiment_id}")
async def training_progress(websocket: WebSocket, experiment_id: str):
    await websocket.accept()
    db: Session = SessionLocal()

    try:
        while True:
            exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
            if not exp:
                await websocket.send_text(json.dumps({"error": "Experiment not found"}))
                break

            payload = {
                "id": exp.id,
                "status": exp.status.value,
                "metrics": exp.metrics or {},
                "training_logs": (exp.training_logs or [])[-20:],  # last 20 log entries
                "started_at": str(exp.started_at) if exp.started_at else None,
                "completed_at": str(exp.completed_at) if exp.completed_at else None,
            }
            await websocket.send_text(json.dumps(payload))

            if exp.status in (TrainingStatus.completed, TrainingStatus.failed, TrainingStatus.cancelled):
                break

            await asyncio.sleep(2)

    except WebSocketDisconnect:
        logger.info(f"WS disconnect: training/{experiment_id}")
    except Exception as e:
        logger.error(f"WS error: {e}")
        try:
            await websocket.send_text(json.dumps({"error": str(e)}))
        except Exception:
            pass
    finally:
        db.close()
        try:
            await websocket.close()
        except Exception:
            pass


@router.websocket("/monitoring/{deployment_id}")
async def deployment_monitoring(websocket: WebSocket, deployment_id: str):
    """Stream live deployment request metrics every 5s."""
    from models.models import Deployment
    await websocket.accept()
    db: Session = SessionLocal()

    try:
        while True:
            dep = db.query(Deployment).filter(Deployment.id == deployment_id).first()
            if not dep:
                await websocket.send_text(json.dumps({"error": "Deployment not found"}))
                break

            payload = {
                "deployment_id": deployment_id,
                "status": dep.status.value,
                "request_count": dep.request_count or 0,
                "avg_latency_ms": dep.avg_latency_ms,
                "error_rate": dep.error_rate or 0,
            }
            await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(5)

    except WebSocketDisconnect:
        logger.info(f"WS disconnect: monitoring/{deployment_id}")
    except Exception as e:
        logger.error(f"WS error: {e}")
    finally:
        db.close()
        try:
            await websocket.close()
        except Exception:
            pass
