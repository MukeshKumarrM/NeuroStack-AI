"""Project CRUD tests."""
import pytest


def test_create_project(client, test_user):
    res = client.post("/api/projects/", json={
        "name": "My Test Project",
        "description": "A test project",
        "type": "classification",
    }, headers=test_user["headers"])
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "My Test Project"
    assert data["type"] == "classification"
    assert data["owner_id"] == test_user["user"].id
    return data


def test_list_projects(client, test_user):
    # Create two projects
    for i in range(2):
        client.post("/api/projects/", json={
            "name": f"List Project {i}",
            "type": "regression",
        }, headers=test_user["headers"])

    res = client.get("/api/projects/", headers=test_user["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)
    assert len(res.json()) >= 2


def test_get_project(client, test_user):
    create_res = client.post("/api/projects/", json={
        "name": "Get Project", "type": "nlp",
    }, headers=test_user["headers"])
    project_id = create_res.json()["id"]

    res = client.get(f"/api/projects/{project_id}", headers=test_user["headers"])
    assert res.status_code == 200
    assert res.json()["id"] == project_id


def test_delete_project(client, test_user):
    create_res = client.post("/api/projects/", json={
        "name": "Delete Project", "type": "classification",
    }, headers=test_user["headers"])
    project_id = create_res.json()["id"]

    res = client.delete(f"/api/projects/{project_id}", headers=test_user["headers"])
    assert res.status_code == 204

    res = client.get(f"/api/projects/{project_id}", headers=test_user["headers"])
    assert res.status_code == 404


def test_project_isolation(client, test_user, db):
    """Users should only see their own projects."""
    from models.models import User, UserRole
    from services.auth import hash_password, create_access_token
    import uuid

    other_user = User(
        id=str(uuid.uuid4()),
        email=f"other_{uuid.uuid4().hex[:6]}@test.com",
        username=f"other_{uuid.uuid4().hex[:6]}",
        full_name="Other User",
        hashed_password=hash_password("pass123"),
        role=UserRole.editor,
        is_active=True,
        is_verified=True,
    )
    db.add(other_user)
    db.commit()
    other_token = create_access_token({"sub": other_user.id})
    other_headers = {"Authorization": f"Bearer {other_token}"}

    client.post("/api/projects/", json={"name": "Other User Project", "type": "classification"},
                headers=other_headers)

    res = client.get("/api/projects/", headers=test_user["headers"])
    project_names = [p["name"] for p in res.json()]
    assert "Other User Project" not in project_names
