"""Tests for the MOCK backend: they check the API contract, not real RAG quality."""

import pytest
from fastapi.testclient import TestClient

from app import config, mock_main

client = TestClient(mock_main.app)
FAKE_PDF = b"%PDF-1.4\n% minimal fake pdf bytes for upload tests\n"


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    mock_main._documents.clear()
    monkeypatch.setattr(config, "MOCK_PROCESSING_SECONDS", 0)


def upload(name="paper.pdf", content=FAKE_PDF):
    return client.post("/api/documents", files={"file": (name, content, "application/pdf")})


def test_health_reports_mock():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["mock"] is True
    assert r.headers["X-Mock-Backend"] == "true"


def test_upload_returns_document_id_and_status():
    r = upload()
    assert r.status_code == 202
    body = r.json()
    assert body["document_id"].startswith("doc_")
    assert body["filename"] == "paper.pdf"
    assert body["status"] in {"processing", "ready"}
    assert body["mock"] is True


def test_upload_is_processing_before_delay(monkeypatch):
    monkeypatch.setattr(config, "MOCK_PROCESSING_SECONDS", 60)
    body = upload().json()
    assert body["status"] == "processing"
    r = client.post("/api/ask", json={"document_id": body["document_id"], "question": "hi"})
    assert r.status_code == 409


@pytest.mark.parametrize(
    "name,content,code",
    [
        ("notes.txt", FAKE_PDF, 415),
        ("paper.pdf", b"", 400),
        ("paper.pdf", b"not a pdf", 415),
    ],
)
def test_upload_rejects_bad_files(name, content, code):
    assert upload(name, content).status_code == code


def test_status_ready_and_unknown_document():
    doc_id = upload().json()["document_id"]
    r = client.get(f"/api/documents/{doc_id}")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"
    assert r.json()["page_count"] is not None
    assert client.get("/api/documents/doc_missing").status_code == 404


def test_failed_document():
    doc_id = upload("fail_test.pdf").json()["document_id"]
    body = client.get(f"/api/documents/{doc_id}").json()
    assert body["status"] == "failed"
    assert body["error"]


def test_ask_returns_answer_with_sources():
    doc_id = upload().json()["document_id"]
    r = client.post(
        "/api/ask",
        json={"document_id": doc_id, "question": "What is the main idea?", "top_k": 3},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["mock"] is True
    assert "MOCK" in body["answer"]
    assert len(body["sources"]) == 3
    for s in body["sources"]:
        assert s["page"] >= 1
        assert s["text"] and s["chunk_id"]


def test_ask_validation_errors():
    doc_id = upload().json()["document_id"]
    assert client.post("/api/ask", json={"document_id": doc_id, "question": ""}).status_code == 422
    assert client.post("/api/ask", json={"document_id": "doc_missing", "question": "x"}).status_code == 404
