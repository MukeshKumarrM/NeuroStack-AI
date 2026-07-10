"""Monitoring and deployment tests."""
import pytest


@pytest.fixture
def deployment(client, test_user, db):
    """Create a project, model version, and deployment."""
    import uuid
    from models.models import Project, ModelVersion, Deployment, DeploymentStatus

    proj = Project(
        id=str(uuid.uuid4()),
        name="Monitor Test Project",
        description="",
        type="classification",
        owner_id=test_user["user"].id,
    )
    db.add(proj)

    model = ModelVersion(
        id=str(uuid.uuid4()),
        name="Test Model",
        version="1.0.0",
        project_id=proj.id,
        algorithm="random_forest",
        framework="sklearn",
        file_path="/nonexistent/model.joblib",
        file_size=1024,
        metrics={"accuracy": 0.92},
    )
    db.add(model)

    dep = Deployment(
        id=str(uuid.uuid4()),
        name="Test Deployment",
        project_id=proj.id,
        model_id=model.id,
        status=DeploymentStatus.running,
        config={},
        request_count=100,
        avg_latency_ms=45.0,
        error_rate=0.01,
    )
    db.add(dep)
    db.commit()
    return dep


def test_monitoring_overview(client, test_user):
    res = client.get("/api/monitoring/overview", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert "total_deployments" in data
    assert "total_requests" in data


def test_deployment_metrics(client, test_user, deployment):
    res = client.get(
        f"/api/monitoring/deployments/{deployment.id}/metrics",
        headers=test_user["headers"]
    )
    assert res.status_code == 200
    data = res.json()
    assert "deployment_id" in data
    assert "request_count" in data


def test_create_snapshot(client, test_user, deployment):
    res = client.post(
        f"/api/monitoring/deployments/{deployment.id}/snapshot",
        json={"data_drift_score": 0.05, "accuracy_drift": 0.02, "prediction_drift": 0.03},
        headers=test_user["headers"]
    )
    assert res.status_code == 200
    data = res.json()
    assert "data_drift_score" in data
    assert "snapshot_at" in data


def test_alerts_after_high_drift(client, test_user, deployment):
    # Create a snapshot with high drift to trigger alerts
    client.post(
        f"/api/monitoring/deployments/{deployment.id}/snapshot",
        json={"data_drift_score": 0.8, "accuracy_drift": 0.3},
        headers=test_user["headers"]
    )
    res = client.get(
        f"/api/monitoring/deployments/{deployment.id}/alerts",
        headers=test_user["headers"]
    )
    assert res.status_code == 200
    alerts = res.json()
    assert len(alerts) > 0


def test_deploy_list(client, test_user):
    res = client.get("/api/deploy/", headers=test_user["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)
