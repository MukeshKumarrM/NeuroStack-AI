"""Dataset upload and analysis tests."""
import io
import pytest


@pytest.fixture
def project(client, test_user):
    res = client.post("/api/projects/", json={"name": "Dataset Test Project", "type": "classification"},
                      headers=test_user["headers"])
    return res.json()


def test_upload_csv_dataset(client, test_user, project):
    csv_content = b"age,income,purchased\n25,50000,1\n30,60000,0\n35,70000,1\n28,55000,1\n"
    res = client.post("/api/datasets/upload",
        data={"project_id": project["id"], "name": "test_dataset"},
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")},
        headers=test_user["headers"],
    )
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "test_dataset"
    assert data["file_type"] == "csv"
    assert data["row_count"] == 4
    assert data["column_count"] == 3
    assert data["quality_score"] is not None
    return data


def test_dataset_analysis_structure(client, test_user, project):
    csv_content = b"feature1,feature2,label\n1.0,2.0,0\n3.0,4.0,1\n5.0,6.0,0\n"
    res = client.post("/api/datasets/upload",
        data={"project_id": project["id"], "name": "analysis_test"},
        files={"file": ("data.csv", io.BytesIO(csv_content), "text/csv")},
        headers=test_user["headers"],
    )
    data = res.json()
    analysis = data.get("analysis_result", {})
    assert "columns" in analysis
    assert "row_count" in analysis
    assert "quality_score" in analysis
    assert "recommended_algorithms" in analysis


def test_list_datasets(client, test_user, project):
    csv_content = b"a,b,c\n1,2,3\n"
    client.post("/api/datasets/upload",
        data={"project_id": project["id"], "name": "list_test"},
        files={"file": ("d.csv", io.BytesIO(csv_content), "text/csv")},
        headers=test_user["headers"],
    )
    res = client.get(f"/api/datasets/?project_id={project['id']}", headers=test_user["headers"])
    assert res.status_code == 200
    assert len(res.json()) >= 1


def test_delete_dataset(client, test_user, project):
    csv_content = b"x,y\n1,2\n"
    res = client.post("/api/datasets/upload",
        data={"project_id": project["id"], "name": "delete_me"},
        files={"file": ("del.csv", io.BytesIO(csv_content), "text/csv")},
        headers=test_user["headers"],
    )
    dataset_id = res.json()["id"]
    del_res = client.delete(f"/api/datasets/{dataset_id}", headers=test_user["headers"])
    assert del_res.status_code == 204
