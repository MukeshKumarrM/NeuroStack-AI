"""Training and experiment tests."""
import io
import pytest


@pytest.fixture
def project_with_dataset(client, test_user):
    """Create a project and upload a CSV dataset."""
    proj_res = client.post("/api/projects/", json={
        "name": "Training Test Project", "type": "classification",
    }, headers=test_user["headers"])
    project = proj_res.json()

    csv = b"f1,f2,f3,label\n1,2,3,0\n4,5,6,1\n7,8,9,0\n2,3,4,1\n5,6,7,0\n"
    csv += csv * 5  # 30 rows for meaningful training
    ds_res = client.post("/api/datasets/upload",
        data={"project_id": project["id"], "name": "train_ds"},
        files={"file": ("train.csv", io.BytesIO(csv), "text/csv")},
        headers=test_user["headers"],
    )
    return {"project": project, "dataset": ds_res.json()}


def test_start_training(client, test_user, project_with_dataset):
    proj = project_with_dataset["project"]
    ds = project_with_dataset["dataset"]

    res = client.post("/api/training/start", json={
        "project_id": proj["id"],
        "dataset_id": ds["id"],
        "name": "Test Experiment",
        "algorithm": "logistic_regression",
        "task_type": "classification",
        "target_column": "label",
        "hyperparameters": {},
    }, headers=test_user["headers"])

    assert res.status_code == 201
    data = res.json()
    assert data["status"] in ("pending", "running", "completed", "failed")
    assert data["name"] == "Test Experiment"
    assert data["algorithm"] == "logistic_regression"
    return data["id"]


def test_get_training_status(client, test_user, project_with_dataset):
    proj = project_with_dataset["project"]
    ds = project_with_dataset["dataset"]

    start_res = client.post("/api/training/start", json={
        "project_id": proj["id"],
        "dataset_id": ds["id"],
        "name": "Status Test",
        "algorithm": "random_forest",
        "task_type": "classification",
        "target_column": "label",
    }, headers=test_user["headers"])
    exp_id = start_res.json()["id"]

    status_res = client.get(f"/api/training/{exp_id}/status",
                             headers=test_user["headers"])
    assert status_res.status_code == 200
    data = status_res.json()
    assert "status" in data
    assert "metrics" in data


def test_list_experiments(client, test_user):
    res = client.get("/api/experiments/", headers=test_user["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_analytics_timeline(client, test_user):
    res = client.get("/api/analytics/experiments/timeline?days=7",
                     headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert "timeline" in data
    assert len(data["timeline"]) <= 7  # May be 0 if no experiments exist for this user


def test_automl_start(client, test_user, project_with_dataset):
    pytest.importorskip("optuna", reason="optuna not installed")
    proj = project_with_dataset["project"]
    ds = project_with_dataset["dataset"]

    res = client.post("/api/automl/run", json={
        "project_id": proj["id"],
        "dataset_id": ds["id"],
        "name": "AutoML Test",
        "task_type": "classification",
        "target_column": "label",
        "n_trials": 2,
        "algorithms": ["logistic_regression"],
    }, headers=test_user["headers"])

    assert res.status_code == 201
    data = res.json()
    assert "experiment_id" in data
    assert "study_id" in data
