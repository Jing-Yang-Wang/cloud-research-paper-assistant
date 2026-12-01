"""API tests for the REAL backend (app/main.py).

Real PDF processing, real local embeddings and ChromaDB (in a temp folder), but a
fake LLM, so no Gemini call is made. FastAPI's TestClient runs background tasks
right after the response, so a document is processed before the next request.
"""

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.documents import DocumentRepository
from app.main import Services, create_app
from app.rag import LLMError
from app.storage import LocalStorage
from app.vector_store import VectorStore


def make_pdf(page_texts):
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


PAPER = make_pdf([
    "Introduction. We present a question answering system for research papers.",
    "Training details. The model was trained on eight GPUs for three days.",
    "Results. Accuracy improved by twelve percent over the baseline.",
])


class FakeLLM:
    def __init__(self):
        self.prompts = []
        self.error = None

    def generate(self, system_instruction, prompt):
        if self.error:
            raise self.error
        self.prompts.append(prompt)
        return "Eight GPUs for three days [p. 2]."


@pytest.fixture
def env(tmp_path):
    llm = FakeLLM()
    services = Services(
        documents=DocumentRepository(str(tmp_path / "documents.db")),
        store=VectorStore(persist_dir=str(tmp_path / "chroma")),
        storage=LocalStorage(str(tmp_path / "uploads")),
        llm=llm,
    )
    with TestClient(create_app(lambda: services)) as client:
        yield client, services, llm, tmp_path


def upload(client, content=PAPER, name="paper.pdf"):
    return client.post("/api/documents", files={"file": (name, content, "application/pdf")})


def test_health_is_not_mock(env):
    client = env[0]
    assert client.get("/api/health").json() == {"status": "ok", "mock": False, "version": "0.1.0"}


def test_upload_process_and_status(env):
    client, services, _, tmp_path = env
    r = upload(client)
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "processing"  # response is sent before processing
    assert body["mock"] is False

    status = client.get(f"/api/documents/{body['document_id']}").json()
    assert status["status"] == "ready"
    assert status["page_count"] == 3
    assert status["chunk_count"] == 3
    assert status["error"] is None
    # original PDF stored, chunks indexed
    assert (tmp_path / "uploads" / f"{body['document_id']}.pdf").read_bytes() == PAPER
    assert services.store.count(body["document_id"]) == 3


def test_ask_returns_answer_with_real_sources(env):
    client, _, llm, _ = env
    doc_id = upload(client).json()["document_id"]
    r = client.post("/api/ask", json={"document_id": doc_id,
                                      "question": "How long was the model trained?", "top_k": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "Eight GPUs for three days [p. 2]."
    assert body["mock"] is False
    assert len(body["sources"]) == 2
    assert body["sources"][0]["page"] == 2  # retrieval found the training page
    assert "eight GPUs" in body["sources"][0]["text"]
    assert "eight GPUs" in llm.prompts[0]


def test_pdf_without_text_becomes_failed(env):
    client = env[0]
    doc_id = upload(client, make_pdf(["", ""]), "scan.pdf").json()["document_id"]
    status = client.get(f"/api/documents/{doc_id}").json()
    assert status["status"] == "failed"
    assert "No extractable text" in status["error"]
    r = client.post("/api/ask", json={"document_id": doc_id, "question": "x"})
    assert r.status_code == 409


def test_broken_pdf_becomes_failed(env):
    client = env[0]
    doc_id = upload(client, b"%PDF-1.4 broken file").json()["document_id"]
    status = client.get(f"/api/documents/{doc_id}").json()
    assert status["status"] == "failed"
    assert status["error"]


@pytest.mark.parametrize("name,content,code", [
    ("notes.txt", PAPER, 415), ("paper.pdf", b"", 400), ("paper.pdf", b"not a pdf", 415),
])
def test_upload_validation(env, name, content, code):
    assert upload(env[0], content, name).status_code == code


def test_unknown_document(env):
    client = env[0]
    assert client.get("/api/documents/doc_missing").status_code == 404
    assert client.post("/api/ask", json={"document_id": "doc_missing", "question": "x"}).status_code == 404


def test_llm_error_returns_503_with_message(env):
    client, _, llm, _ = env
    doc_id = upload(client).json()["document_id"]
    llm.error = LLMError("LLM rate limit reached, please try again in a minute.")
    r = client.post("/api/ask", json={"document_id": doc_id, "question": "x"})
    assert r.status_code == 503
    assert "rate limit" in r.json()["detail"]


def test_missing_llm_key_returns_503(env):
    client, services, _, _ = env
    doc_id = upload(client).json()["document_id"]
    services.llm = None
    r = client.post("/api/ask", json={"document_id": doc_id, "question": "x"})
    assert r.status_code == 503
    assert "LLM_API_KEY" in r.json()["detail"]


def test_status_survives_restart(env):
    client, services, _, tmp_path = env
    doc_id = upload(client).json()["document_id"]
    reopened = DocumentRepository(str(tmp_path / "documents.db"))
    assert reopened.get(doc_id).status.value == "ready"
