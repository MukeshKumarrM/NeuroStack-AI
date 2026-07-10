"""Basic health and root endpoint tests."""

def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_root(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "NeuroStack" in res.json()["message"]


def test_api_docs_accessible(client):
    res = client.get("/api/docs")
    assert res.status_code == 200


def test_notifications_list(client, test_user):
    res = client.get("/api/notifications/", headers=test_user["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_analytics_overview(client, test_user):
    res = client.get("/api/analytics/overview", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert "projects" in data
    assert "experiments" in data
    assert "models" in data


def test_billing_plans(client):
    res = client.get("/api/billing/plans")
    assert res.status_code == 200
    plans = res.json()["plans"]
    assert "free" in plans
    assert "pro" in plans
    assert "enterprise" in plans


def test_billing_usage(client, test_user):
    res = client.get("/api/billing/usage", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert "usage" in data
    assert "plan" in data
