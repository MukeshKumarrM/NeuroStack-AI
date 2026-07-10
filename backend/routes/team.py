"""
Team management — invite members, set roles, list team per project.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from typing import Optional
from database import get_db
from models.models import TeamMember, User, Project, UserRole, Notification
from services.auth import get_current_user
import uuid

router = APIRouter()


class InviteRequest(BaseModel):
    email: EmailStr
    role: str = "viewer"
    project_id: str


class UpdateRoleRequest(BaseModel):
    role: str


def _member_dict(m: TeamMember, user: Optional[User] = None) -> dict:
    return {
        "id": m.id,
        "project_id": m.project_id,
        "user_id": m.user_id,
        "role": m.role.value,
        "invited_at": str(m.invited_at),
        "user": {
            "email": user.email,
            "full_name": user.full_name,
            "username": user.username,
            "avatar_url": user.avatar_url,
        } if user else None,
    }


@router.get("/projects/{project_id}/members")
def list_members(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    members = db.query(TeamMember).filter(TeamMember.project_id == project_id).all()
    result = []
    for m in members:
        user = db.query(User).filter(User.id == m.user_id).first()
        result.append(_member_dict(m, user))
    return result


@router.post("/projects/{project_id}/invite", status_code=201)
def invite_member(
    project_id: str,
    data: InviteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found or insufficient permissions")

    # Validate role
    valid_roles = [r.value for r in UserRole]
    if data.role not in valid_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role. Valid: {valid_roles}")

    # Find user by email
    invited_user = db.query(User).filter(User.email == data.email).first()
    if not invited_user:
        raise HTTPException(status_code=404, detail="No user with that email. They must register first.")

    if invited_user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot invite yourself")

    # Check if already a member
    existing = db.query(TeamMember).filter(
        TeamMember.project_id == project_id,
        TeamMember.user_id == invited_user.id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="User is already a team member")

    member = TeamMember(
        id=str(uuid.uuid4()),
        project_id=project_id,
        user_id=invited_user.id,
        role=UserRole(data.role),
    )
    db.add(member)

    # Send in-app notification
    notif = Notification(
        id=str(uuid.uuid4()),
        user_id=invited_user.id,
        title=f"Invited to project: {project.name}",
        message=f"{current_user.full_name} invited you to collaborate on '{project.name}' as {data.role}.",
        type="info",
    )
    db.add(notif)
    db.commit()

    # Optionally send email
    try:
        from services.email import send_notification_email
        send_notification_email(
            invited_user.email,
            invited_user.full_name,
            f"You're invited to {project.name}",
            f"{current_user.full_name} has invited you to collaborate on the project '{project.name}' with the role '{data.role}'.\n\nLog in to NeuroStack AI to get started.",
        )
    except Exception:
        pass

    return _member_dict(member, invited_user)


@router.patch("/members/{member_id}")
def update_member_role(
    member_id: str,
    data: UpdateRoleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = db.query(TeamMember).filter(TeamMember.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    project = db.query(Project).filter(
        Project.id == member.project_id, Project.owner_id == current_user.id
    ).first()
    if not project:
        raise HTTPException(status_code=403, detail="Only project owner can change roles")

    valid_roles = [r.value for r in UserRole]
    if data.role not in valid_roles:
        raise HTTPException(status_code=400, detail=f"Invalid role. Valid: {valid_roles}")

    member.role = UserRole(data.role)
    db.commit()
    db.refresh(member)
    user = db.query(User).filter(User.id == member.user_id).first()
    return _member_dict(member, user)


@router.delete("/members/{member_id}", status_code=204)
def remove_member(
    member_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    member = db.query(TeamMember).filter(TeamMember.id == member_id).first()
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    project = db.query(Project).filter(Project.id == member.project_id).first()
    if project and project.owner_id != current_user.id and member.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    db.delete(member)
    db.commit()
