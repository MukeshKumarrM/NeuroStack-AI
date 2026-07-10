"""
Billing — subscription plans, usage tracking, invoices.
In production, wire Stripe webhooks here. For now, DB-backed usage tracking.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from typing import Optional
from database import get_db
from models.models import (
    User, Project, Dataset, Experiment, ModelVersion,
    Deployment, DeploymentStatus
)
from services.auth import get_current_user
from datetime import datetime, timedelta
import uuid

router = APIRouter()

PLANS = {
    "free": {
        "name": "Free",
        "price_monthly": 0,
        "limits": {
            "projects": 3,
            "datasets_gb": 5,
            "experiments_per_month": 10,
            "deployments": 1,
            "api_requests_per_month": 1000,
            "team_members": 1,
        },
        "features": ["Dataset Studio", "Training Studio (basic)", "Model Registry", "Community support"],
    },
    "pro": {
        "name": "Pro",
        "price_monthly": 49,
        "limits": {
            "projects": 25,
            "datasets_gb": 100,
            "experiments_per_month": 200,
            "deployments": 10,
            "api_requests_per_month": 100000,
            "team_members": 5,
        },
        "features": [
            "Everything in Free", "AutoML", "RAG Platform",
            "Computer Vision Lab", "Monitoring & Alerts",
            "PDF Reports", "Priority support",
        ],
    },
    "enterprise": {
        "name": "Enterprise",
        "price_monthly": 299,
        "limits": {
            "projects": -1,       # unlimited
            "datasets_gb": -1,
            "experiments_per_month": -1,
            "deployments": -1,
            "api_requests_per_month": -1,
            "team_members": -1,
        },
        "features": [
            "Everything in Pro", "SSO/SAML", "RBAC", "Audit Logs",
            "Custom integrations", "SLA", "Dedicated support",
            "On-premise deployment", "Custom models",
        ],
    },
}


def _get_current_usage(user_id: str, db: Session) -> dict:
    """Compute real usage from DB records."""
    projects = db.query(Project).filter(Project.owner_id == user_id).count()

    dataset_size = db.query(func.sum(Dataset.file_size)).join(
        Project, Dataset.project_id == Project.id
    ).filter(Project.owner_id == user_id).scalar() or 0

    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0)
    experiments = db.query(Experiment).join(
        Project, Experiment.project_id == Project.id
    ).filter(
        Project.owner_id == user_id,
        Experiment.created_at >= month_start
    ).count()

    deployments = db.query(Deployment).join(
        Project, Deployment.project_id == Project.id
    ).filter(Project.owner_id == user_id).count()

    api_requests = db.query(func.sum(Deployment.request_count)).join(
        Project, Deployment.project_id == Project.id
    ).filter(
        Project.owner_id == user_id,
    ).scalar() or 0

    return {
        "projects": projects,
        "datasets_gb": round(dataset_size / (1024 ** 3), 3),
        "experiments_this_month": experiments,
        "deployments": deployments,
        "api_requests_total": int(api_requests),
    }


@router.get("/plans")
def list_plans():
    return {"plans": PLANS}


@router.get("/usage")
def get_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    usage = _get_current_usage(current_user.id, db)
    # Default to "pro" plan for existing users (would come from DB in production)
    plan_key = getattr(current_user, "plan", "pro") or "pro"
    plan = PLANS.get(plan_key, PLANS["pro"])

    def pct(used, limit):
        if limit == -1:
            return 0
        return round(used / limit * 100, 1) if limit else 0

    limits = plan["limits"]
    return {
        "plan": plan_key,
        "plan_details": plan,
        "usage": usage,
        "utilization": {
            "projects": pct(usage["projects"], limits["projects"]),
            "datasets_gb": pct(usage["datasets_gb"], limits["datasets_gb"]),
            "experiments_this_month": pct(usage["experiments_this_month"], limits["experiments_per_month"]),
            "deployments": pct(usage["deployments"], limits["deployments"]),
        },
        "billing_period": {
            "start": datetime.utcnow().replace(day=1).strftime("%Y-%m-%d"),
            "end": (datetime.utcnow().replace(day=1) + timedelta(days=32)).replace(day=1).strftime("%Y-%m-%d"),
        },
    }


@router.get("/invoices")
def list_invoices(current_user: User = Depends(get_current_user)):
    """Returns mock invoice history. Wire to Stripe in production."""
    now = datetime.utcnow()
    invoices = []
    for i in range(3):
        month = (now - timedelta(days=30 * i)).strftime("%B %Y")
        invoices.append({
            "id": f"inv_{uuid.uuid4().hex[:8]}",
            "period": month,
            "amount": 49.00,
            "currency": "USD",
            "status": "paid",
            "created_at": (now - timedelta(days=30 * i)).strftime("%Y-%m-%d"),
            "download_url": None,  # Wire to Stripe invoice PDF
        })
    return {"invoices": invoices}


@router.post("/upgrade")
def upgrade_plan(
    body: dict,
    current_user: User = Depends(get_current_user),
):
    """In production, redirect to Stripe checkout. Returns upgrade instructions."""
    target_plan = body.get("plan", "pro")
    if target_plan not in PLANS:
        raise HTTPException(status_code=400, detail=f"Unknown plan: {target_plan}")
    return {
        "message": f"To upgrade to {PLANS[target_plan]['name']}, connect your Stripe account.",
        "checkout_url": None,  # Set to Stripe checkout URL when STRIPE_KEY is configured
        "plan": target_plan,
        "price": PLANS[target_plan]["price_monthly"],
    }
