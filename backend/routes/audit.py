"""Audit log route — record and query all platform actions."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from typing import Optional
from database import get_db
from models.models import AuditLog, User
from services.auth import get_current_user
import uuid

router = APIRouter()


def log_action(db: Session, user_id: Optional[str], action: str,
               resource_type: str = None, resource_id: str = None,
               details: dict = None, ip: str = None):
    """Helper to create audit log entries from any route."""
    entry = AuditLog(
        id=str(uuid.uuid4()),
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        ip_address=ip,
    )
    db.add(entry)
    db.commit()


def _log_dict(log: AuditLog) -> dict:
    return {
        "id": log.id,
        "user_id": log.user_id,
        "action": log.action,
        "resource_type": log.resource_type,
        "resource_id": log.resource_id,
        "details": log.details or {},
        "ip_address": log.ip_address,
        "created_at": str(log.created_at),
    }


@router.get("/")
def list_audit_logs(
    resource_type: Optional[str] = None,
    user_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(AuditLog)
    if resource_type:
        q = q.filter(AuditLog.resource_type == resource_type)
    if user_id:
        q = q.filter(AuditLog.user_id == user_id)
    elif current_user.role.value != "admin":
        q = q.filter(AuditLog.user_id == current_user.id)

    total = q.count()
    logs = q.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
    return {"total": total, "items": [_log_dict(l) for l in logs]}


@router.delete("/clear", status_code=204)
def clear_old_logs(
    days: int = 90,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Admin-only: clear audit logs older than N days."""
    if current_user.role.value != "admin":
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Admin required")
    from datetime import datetime, timedelta
    cutoff = datetime.utcnow() - timedelta(days=days)
    db.query(AuditLog).filter(AuditLog.created_at < cutoff).delete()
    db.commit()
