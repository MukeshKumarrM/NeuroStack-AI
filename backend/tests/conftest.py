"""Pytest configuration and shared fixtures for NeuroStack AI tests."""
import os
# Must set before importing app modules that read config at import time
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-32-chars-minimum!")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
os.environ.setdefault("MINIO_ENDPOINT", "localhost:9000")
os.environ.setdefault("QDRANT_HOST", "localhost")
os.environ.setdefault("ANTHROPIC_API_KEY", "")
os.environ.setdefault("OPENAI_API_KEY", "")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Patch database module before importing app
import database
database.engine = engine
database.SessionLocal = TestingSessionLocal

from database import Base, get_db
from app import app

app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def create_tables():
    Base.metadata.create_all(bind=engine)
    # Also create pipeline table
    try:
        from routes.pipelines import Pipeline
        Pipeline.__table__.create(bind=engine, checkfirst=True)
    except Exception:
        pass
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def test_user(db):
    import uuid
    from models.models import User, UserRole
    from services.auth import hash_password, create_access_token
    user = User(
        id=str(uuid.uuid4()),
        email=f"test_{uuid.uuid4().hex[:8]}@neurostack.test",
        username=f"testuser_{uuid.uuid4().hex[:6]}",
        full_name="Test User",
        hashed_password=hash_password("testpassword123"),
        role=UserRole.editor,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": user.id})
    return {"user": user, "token": token, "headers": {"Authorization": f"Bearer {token}"}}


@pytest.fixture
def admin_user(db):
    import uuid
    from models.models import User, UserRole
    from services.auth import hash_password, create_access_token
    user = User(
        id=str(uuid.uuid4()),
        email=f"admin_{uuid.uuid4().hex[:8]}@neurostack.test",
        username=f"admin_{uuid.uuid4().hex[:6]}",
        full_name="Admin User",
        hashed_password=hash_password("adminpassword123"),
        role=UserRole.admin,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": user.id})
    return {"user": user, "token": token, "headers": {"Authorization": f"Bearer {token}"}}
