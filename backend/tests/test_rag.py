"""RAG document and chat tests."""
import io
import pytest


def test_list_documents_empty(client, test_user):
    res = client.get("/api/rag/documents", headers=test_user["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_upload_text_document(client, test_user):
    content = b"NeuroStack AI is an enterprise MLOps platform. It supports training, deployment, and monitoring of machine learning models. The platform includes RAG capabilities for document Q&A."
    res = client.post("/api/rag/documents/upload",
        data={},
        files={"file": ("test_doc.txt", io.BytesIO(content), "text/plain")},
        headers=test_user["headers"],
    )
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "test_doc.txt"
    assert data["file_type"] == "txt"
    assert data["chunk_count"] > 0
    return data


def test_chat_with_document(client, test_user):
    # Upload first
    content = b"The NeuroStack platform supports Python and supports scikit-learn models. Training accuracy can exceed 95 percent on clean datasets."
    doc_res = client.post("/api/rag/documents/upload",
        files={"file": ("qa_doc.txt", io.BytesIO(content), "text/plain")},
        headers=test_user["headers"],
    )
    doc_id = doc_res.json()["id"]

    # Chat
    res = client.post("/api/rag/chat", json={
        "session_id": "test_session_001",
        "document_id": doc_id,
        "question": "What does NeuroStack support?",
    }, headers=test_user["headers"])

    assert res.status_code == 200
    data = res.json()
    assert "answer" in data
    assert len(data["answer"]) > 0


def test_chat_history(client, test_user):
    content = b"Short document for history test."
    doc_res = client.post("/api/rag/documents/upload",
        files={"file": ("hist.txt", io.BytesIO(content), "text/plain")},
        headers=test_user["headers"],
    )
    doc_id = doc_res.json()["id"]

    session_id = "history_test_session"
    client.post("/api/rag/chat", json={
        "session_id": session_id, "document_id": doc_id,
        "question": "What is this document about?",
    }, headers=test_user["headers"])

    res = client.get(f"/api/rag/chat/{session_id}/history",
                     headers=test_user["headers"])
    assert res.status_code == 200
    msgs = res.json()
    assert len(msgs) >= 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"


def test_delete_document(client, test_user):
    content = b"Delete me."
    doc_res = client.post("/api/rag/documents/upload",
        files={"file": ("del.txt", io.BytesIO(content), "text/plain")},
        headers=test_user["headers"],
    )
    doc_id = doc_res.json()["id"]

    del_res = client.delete(f"/api/rag/documents/{doc_id}",
                             headers=test_user["headers"])
    assert del_res.status_code == 204
