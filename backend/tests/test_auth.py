"""Authentication endpoint tests."""
import pytest


def test_register_success(client):
    res = client.post("/api/auth/register", json={
        "email": "newuser@test.com",
        "username": "newuser",
        "full_name": "New User",
        "password": "securepass123",
    })
    assert res.status_code == 201
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == "newuser@test.com"
    assert data["user"]["username"] == "newuser"


def test_register_duplicate_email(client):
    payload = {
        "email": "duplicate@test.com",
        "username": "dupuser1",
        "full_name": "Dup User",
        "password": "pass123",
    }
    client.post("/api/auth/register", json=payload)
    payload["username"] = "dupuser2"
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 400
    assert "Email already registered" in res.json()["detail"]


def test_register_duplicate_username(client):
    client.post("/api/auth/register", json={
        "email": "user1@test.com", "username": "sameusername",
        "full_name": "User 1", "password": "pass123",
    })
    res = client.post("/api/auth/register", json={
        "email": "user2@test.com", "username": "sameusername",
        "full_name": "User 2", "password": "pass123",
    })
    assert res.status_code == 400


def test_login_success(client):
    client.post("/api/auth/register", json={
        "email": "logintest@test.com", "username": "logintest",
        "full_name": "Login Test", "password": "mypassword123",
    })
    res = client.post("/api/auth/login", json={
        "email": "logintest@test.com",
        "password": "mypassword123",
    })
    assert res.status_code == 200
    assert "access_token" in res.json()


def test_login_wrong_password(client):
    client.post("/api/auth/register", json={
        "email": "wrongpw@test.com", "username": "wrongpw",
        "full_name": "Wrong PW", "password": "correctpass",
    })
    res = client.post("/api/auth/login", json={
        "email": "wrongpw@test.com",
        "password": "wrongpassword",
    })
    assert res.status_code == 401


def test_get_me(client, test_user):
    res = client.get("/api/auth/me", headers=test_user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == test_user["user"].email
    assert data["id"] == test_user["user"].id


def test_get_me_unauthenticated(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_refresh_token(client):
    res = client.post("/api/auth/register", json={
        "email": "refresh@test.com", "username": "refreshtest",
        "full_name": "Refresh Test", "password": "pass123",
    })
    refresh_token = res.json()["refresh_token"]
    res2 = client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert res2.status_code == 200
    assert "access_token" in res2.json()


def test_update_profile(client, test_user):
    res = client.patch("/api/auth/me", json={"full_name": "Updated Name"},
                       headers=test_user["headers"])
    assert res.status_code == 200
    assert res.json()["full_name"] == "Updated Name"


def test_forgot_password_always_succeeds(client):
    """Should return 200 regardless of whether email exists (prevent enumeration)."""
    res = client.post("/api/auth/forgot-password", json={"email": "nonexistent@test.com"})
    assert res.status_code == 200
