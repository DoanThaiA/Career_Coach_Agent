import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.database import mongodb


@pytest.fixture
def client():
    # Not used as a context manager: lifespan (MongoDB index creation) is skipped.
    return TestClient(create_app(), raise_server_exceptions=False)


@pytest.fixture
def fake_cv_repo(monkeypatch, sample_cv):
    store = {"abc": {"_id": "abc", "task_id": "t1", **sample_cv.model_dump()}}

    async def get(doc_id):
        return store.get(doc_id)

    async def update(doc_id, data):
        store[doc_id].update(data)
        return True

    async def delete(doc_id):
        return store.pop(doc_id, None) is not None

    monkeypatch.setattr(mongodb.cv_repository, "get", get)
    monkeypatch.setattr(mongodb.cv_repository, "update", update)
    monkeypatch.setattr(mongodb.cv_repository, "delete", delete)
    return store


def test_get_missing_cv_returns_404(client, fake_cv_repo):
    response = client.get("/api/v1/documents/cvs/nope")
    assert response.status_code == 404
    assert response.json()["detail"] == "CV không tồn tại"


def test_update_cv_validates_and_protects_metadata(client, fake_cv_repo):
    ok = client.put("/api/v1/documents/cvs/abc", json={"candidate_info": {"full_name": "New"}, "task_id": "hack"})
    assert ok.status_code == 200
    assert fake_cv_repo["abc"]["candidate_info"]["full_name"] == "New"
    assert fake_cv_repo["abc"]["task_id"] == "t1"

    bad = client.put("/api/v1/documents/cvs/abc", json={"work_experience": "not-a-list"})
    assert bad.status_code == 422


def test_delete_missing_cv_returns_404(client, fake_cv_repo):
    assert client.delete("/api/v1/documents/cvs/nope").status_code == 404
    assert client.delete("/api/v1/documents/cvs/abc").status_code == 200


def test_upload_rejects_unsupported_extension(client):
    response = client.post(
        "/api/v1/documents/upload",
        files={"file": ("photo.png", b"x", "image/png")},
        data={"doc_type": "cv"},
    )
    assert response.status_code == 422


def test_interview_answer_validation_and_unknown_session(client):
    assert client.post("/api/v1/interview/answer", json={"thread_id": "x", "answer": ""}).status_code == 422
    assert client.post("/api/v1/interview/answer", json={"thread_id": "x", "answer": "hi"}).status_code == 404
    assert client.get("/api/v1/interview/status/x").status_code == 404


def test_health_reports_dependencies(client, monkeypatch):
    async def ping():
        return False

    monkeypatch.setattr(mongodb.MongoDB, "ping", ping)
    monkeypatch.setattr("src.api.app._celery_status", lambda: "disconnected")

    body = client.get("/health").json()
    assert body["status"] == "degraded"
    assert body["mongo_status"] == "disconnected"
