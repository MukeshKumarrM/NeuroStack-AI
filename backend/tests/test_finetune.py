"""Fine-tuning endpoint tests."""
import pytest


def test_supported_models(client, test_user):
    res = client.get("/api/finetuning/models/supported", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert "openai" in data
    assert "local" in data
    assert len(data["openai"]) > 0
    assert len(data["local"]) > 0


def test_list_finetune_jobs_empty(client, test_user):
    res = client.get("/api/finetuning/", headers=test_user["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_create_finetune_job_no_api_key(client, test_user):
    """Without OPENAI_API_KEY job should be created but will fail in background."""
    res = client.post("/api/finetuning/", json={
        "name": "Test Job",
        "provider": "openai",
        "base_model": "gpt-3.5-turbo",
        "training_data": [
            {"prompt": "What is ML?", "completion": "Machine Learning is a subset of AI."},
            {"prompt": "What is AI?", "completion": "AI stands for Artificial Intelligence."},
        ],
        "n_epochs": 1,
    }, headers=test_user["headers"])
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Test Job"
    assert data["status"] in ("pending", "running", "failed")
    assert data["n_training_pairs"] == 2


def test_get_finetune_job(client, test_user):
    create_res = client.post("/api/finetuning/", json={
        "name": "Get Test Job",
        "provider": "openai",
        "base_model": "gpt-3.5-turbo",
        "training_data": [{"prompt": "Hello", "completion": "Hi there!"}],
    }, headers=test_user["headers"])
    job_id = create_res.json()["id"]

    res = client.get(f"/api/finetuning/{job_id}", headers=test_user["headers"])
    assert res.status_code == 200
    assert res.json()["id"] == job_id


def test_cancel_finetune_job(client, test_user):
    create_res = client.post("/api/finetuning/", json={
        "name": "Cancel Test Job",
        "provider": "openai",
        "base_model": "gpt-3.5-turbo",
        "training_data": [{"prompt": "Q", "completion": "A"}],
    }, headers=test_user["headers"])
    job_id = create_res.json()["id"]

    res = client.delete(f"/api/finetuning/{job_id}", headers=test_user["headers"])
    assert res.status_code == 204

    get_res = client.get(f"/api/finetuning/{job_id}", headers=test_user["headers"])
    assert get_res.json()["status"] == "cancelled"


def test_2fa_status_default(client, test_user):
    res = client.get("/api/auth/me/2fa-status", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["totp_enabled"] is False
    assert data["has_secret"] is False


def test_2fa_setup_and_verify(client, test_user):
    pytest.importorskip("pyotp", reason="pyotp not installed")
    import pyotp

    setup_res = client.post("/api/auth/2fa/setup", headers=test_user["headers"])
    assert setup_res.status_code == 200
    data = setup_res.json()
    assert "secret" in data
    assert "qr_code" in data

    secret = data["secret"]
    totp = pyotp.TOTP(secret)
    code = totp.now()

    verify_res = client.post("/api/auth/2fa/verify",
        json={"code": code}, headers=test_user["headers"])
    assert verify_res.status_code == 200
    assert verify_res.json()["totp_enabled"] is True


def test_billing_usage_with_plan(client, test_user):
    res = client.get("/api/billing/usage", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert "plan" in data
    assert "usage" in data
    assert "utilization" in data
    assert "billing_period" in data
