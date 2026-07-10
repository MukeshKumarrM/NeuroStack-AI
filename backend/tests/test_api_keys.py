"""API key management tests."""
import pytest


def test_create_api_key(client, test_user):
    res = client.post("/api/keys/", json={"name": "My Key"},
                      headers=test_user["headers"])
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "My Key"
    assert "key_prefix" in data
    assert data["is_active"] is True
    # raw_key should be present on creation only
    assert "raw_key" in data


def test_list_api_keys(client, test_user):
    client.post("/api/keys/", json={"name": "List Key 1"}, headers=test_user["headers"])
    client.post("/api/keys/", json={"name": "List Key 2"}, headers=test_user["headers"])
    res = client.get("/api/keys/", headers=test_user["headers"])
    assert res.status_code == 200
    assert len(res.json()) >= 2


def test_revoke_api_key(client, test_user):
    create_res = client.post("/api/keys/", json={"name": "Revoke Me"},
                              headers=test_user["headers"])
    key_id = create_res.json()["id"]
    res = client.delete(f"/api/keys/{key_id}", headers=test_user["headers"])
    assert res.status_code in (200, 204)


def test_raw_key_not_in_list(client, test_user):
    """Raw key should never appear in list responses."""
    client.post("/api/keys/", json={"name": "Security Test"}, headers=test_user["headers"])
    list_res = client.get("/api/keys/", headers=test_user["headers"])
    for key in list_res.json():
        assert "raw_key" not in key
