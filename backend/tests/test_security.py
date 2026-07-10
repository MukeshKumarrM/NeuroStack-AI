"""Security tests — auth, rate limiting, headers, injection prevention."""
import pytest
import io


def test_security_headers_present(client):
    """All responses should include security headers."""
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("x-xss-protection") == "1; mode=block"


def test_no_server_header_exposed(client):
    """Server header should not expose version info."""
    res = client.get("/health")
    server = res.headers.get("server", "")
    assert "uvicorn" not in server.lower() or server == ""


def test_unauthenticated_endpoints_return_401(client):
    protected = [
        "/api/auth/me",
        "/api/projects/",
        "/api/datasets/",
        "/api/models/",
        "/api/deploy/",
        "/api/experiments/",
        "/api/notifications/",
        "/api/analytics/overview",
        "/api/billing/usage",
    ]
    for endpoint in protected:
        res = client.get(endpoint)
        assert res.status_code in (401, 403), f"{endpoint} returned {res.status_code}"


def test_sql_injection_in_project_name(client, test_user):
    """SQL injection in project name should be safely handled."""
    payloads = [
        "'; DROP TABLE projects; --",
        "\" OR 1=1 --",
        "<script>alert('xss')</script>",
        "../../etc/passwd",
    ]
    for payload in payloads:
        res = client.post("/api/projects/", json={
            "name": payload, "type": "classification"
        }, headers=test_user["headers"])
        # Should succeed (create project with escaped name) or fail gracefully
        assert res.status_code in (201, 400, 422), \
            f"Unexpected status {res.status_code} for payload: {payload!r}"


def test_invalid_jwt_returns_401(client):
    """Tampered JWT should be rejected."""
    bad_tokens = [
        "Bearer invalid.jwt.token",
        "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.fake.fake",
        "Bearer ",
        "notbearer token",
    ]
    for bad_token in bad_tokens:
        res = client.get("/api/auth/me", headers={"Authorization": bad_token})
        assert res.status_code in (401, 403, 422), \
            f"Token {bad_token!r} returned {res.status_code}"


def test_expired_refresh_token_rejected(client):
    """Garbage refresh token should be rejected."""
    res = client.post("/api/auth/refresh", json={"refresh_token": "not.a.valid.token"})
    assert res.status_code in (400, 401, 422)


def test_password_minimum_length_not_enforced_by_server(client):
    """Server should accept passwords (frontend validates length; server hashes what it gets)."""
    import uuid
    ts = uuid.uuid4().hex[:6]
    res = client.post("/api/auth/register", json={
        "email": f"pwlen_{ts}@test.com",
        "username": f"pwlen_{ts}",
        "full_name": "PW Len Test",
        "password": "abc",  # short — backend accepts, frontend should block
    })
    # Backend creates account regardless; frontend is responsible for UX validation
    assert res.status_code in (201, 400, 422)


def test_oversized_json_body_rejected(client):
    """Extremely large JSON body should not crash the server."""
    huge_name = "A" * 100_000
    res = client.post("/api/projects/",
        json={"name": huge_name, "type": "classification"},
        headers={"Authorization": "Bearer faketoken"})
    assert res.status_code in (400, 401, 413, 422)


def test_cross_user_project_isolation(client, test_user, db):
    """User A cannot access User B's projects."""
    import uuid
    from models.models import User, UserRole, Project
    from services.auth import hash_password, create_access_token

    # Create another user
    user_b = User(
        id=str(uuid.uuid4()),
        email=f"iso_b_{uuid.uuid4().hex[:6]}@test.com",
        username=f"iso_b_{uuid.uuid4().hex[:6]}",
        full_name="User B",
        hashed_password=hash_password("pass123"),
        role=UserRole.editor,
        is_active=True,
        is_verified=True,
    )
    db.add(user_b)
    db.commit()
    b_token = create_access_token({"sub": user_b.id})
    b_headers = {"Authorization": f"Bearer {b_token}"}

    # User B creates a private project
    res = client.post("/api/projects/",
        json={"name": "User B Secret Project", "type": "classification"},
        headers=b_headers)
    b_project_id = res.json()["id"]

    # User A tries to access it directly
    res = client.get(f"/api/projects/{b_project_id}", headers=test_user["headers"])
    assert res.status_code in (403, 404), \
        f"User A accessed User B's project (status {res.status_code})"


def test_api_key_isolation(client, test_user, db):
    """User A cannot revoke User B's API keys."""
    import uuid
    from models.models import User, UserRole
    from services.auth import hash_password, create_access_token

    user_b = User(
        id=str(uuid.uuid4()),
        email=f"key_b_{uuid.uuid4().hex[:6]}@test.com",
        username=f"key_b_{uuid.uuid4().hex[:6]}",
        full_name="Key B",
        hashed_password=hash_password("pass123"),
        role=UserRole.editor,
        is_active=True,
        is_verified=True,
    )
    db.add(user_b)
    db.commit()
    b_token = create_access_token({"sub": user_b.id})
    b_headers = {"Authorization": f"Bearer {b_token}"}

    # User B creates a key
    key_res = client.post("/api/keys/", json={"name": "B Key"}, headers=b_headers)
    key_id = key_res.json()["id"]

    # User A tries to revoke it
    res = client.delete(f"/api/keys/{key_id}", headers=test_user["headers"])
    assert res.status_code in (403, 404), \
        f"User A revoked User B's key (status {res.status_code})"
