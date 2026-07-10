from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from database import get_db
from models.models import APIKey, User
from services.auth import get_current_user
import uuid, secrets, hashlib

router = APIRouter()


class KeyCreate(BaseModel):
    name: str
    permissions: list = ["predict"]
    expires_days: Optional[int] = None


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


@router.get("/")
def list_keys(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    keys = db.query(APIKey).filter(APIKey.user_id == current_user.id, APIKey.is_active == True).all()
    return [{"id": k.id, "name": k.name, "key_prefix": k.key_prefix,
             "permissions": k.permissions or [], "request_count": k.request_count or 0,
             "is_active": k.is_active,
             "last_used_at": str(k.last_used_at) if k.last_used_at else None,
             "created_at": str(k.created_at)} for k in keys]


@router.post("/", status_code=201)
def create_key(data: KeyCreate, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_user)):
    raw_key = "ns_live_" + secrets.token_urlsafe(40)
    key = APIKey(
        id=str(uuid.uuid4()), user_id=current_user.id, name=data.name,
        key_hash=_hash_key(raw_key), key_prefix=raw_key[:12],
        permissions=data.permissions, is_active=True,
    )
    db.add(key); db.commit()
    return {"id": key.id, "name": key.name, "raw_key": raw_key, "key": raw_key,
            "key_prefix": key.key_prefix, "is_active": True, "request_count": 0,
            "message": "Store this key — it won't be shown again."}


@router.delete("/{key_id}", status_code=204)
def revoke_key(key_id: str, db: Session = Depends(get_db),
               current_user: User = Depends(get_current_user)):
    key = db.query(APIKey).filter(APIKey.id == key_id, APIKey.user_id == current_user.id).first()
    if not key:
        raise HTTPException(status_code=404, detail="Key not found")
    key.is_active = False; db.commit()


@router.get("/experiments")
def list_experiments_stub(db: Session = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    return []
