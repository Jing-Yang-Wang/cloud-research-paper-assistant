"""MOCK backend for frontend development.

!!! Everything returned here is FAKE. !!!
No PDF parsing, no embeddings, no vector search, no LLM call happens here.
It only implements the API contract (app/schemas.py, docs/api-contract.md)
so the frontend can be built before the real RAG backend is ready.
Every response carries `"mock": true` and an `X-Mock-Backend: true` header.

Mock behaviour:
- Uploaded documents are kept in memory (lost on restart).
- A document is "processing" for MOCK_PROCESSING_SECONDS, then "ready".
- A filename containing "fail" (e.g. fail_test.pdf) ends as "failed",
  so the frontend can test its error state.

Run:  uvicorn app.mock_main:app --reload --port 8000   (from the backend/ folder)
"""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.schemas import (
    AskRequest,
    AskResponse,
    DocumentResponse,
    DocumentStatus,
    HealthResponse,
    SourceReference,
)

app = FastAPI(
    title="Research Paper Assistant API (MOCK)",
    version=config.APP_VERSION,
    description="MOCK backend: all data is fake. Do not use as real RAG output.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def mark_mock(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Mock-Backend"] = "true"
    return response


# document_id -> {"filename": str, "created_at": datetime, "will_fail": bool}
_documents: dict[str, dict] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _document_view(document_id: str) -> DocumentResponse:
    doc = _documents[document_id]
    elapsed = (_now() - doc["created_at"]).total_seconds()
    done = elapsed >= config.MOCK_PROCESSING_SECONDS

    finished_at = doc["created_at"] + timedelta(seconds=config.MOCK_PROCESSING_SECONDS)

    if not done:
        state, updated_at = DocumentStatus.PROCESSING, doc["created_at"]
    elif doc["will_fail"]:
        state, updated_at = DocumentStatus.FAILED, finished_at
    else:
        state, updated_at = DocumentStatus.READY, finished_at

    return DocumentResponse(
        document_id=document_id,
        filename=doc["filename"],
        status=state,
        page_count=12 if state == DocumentStatus.READY else None,
        chunk_count=48 if state == DocumentStatus.READY else None,
        error="[MOCK] Simulated processing failure." if state == DocumentStatus.FAILED else None,
        created_at=doc["created_at"],
        updated_at=updated_at,
        mock=True,
    )


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", mock=True, version=config.APP_VERSION)


@app.post(
    "/api/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(file: UploadFile = File(...)) -> DocumentResponse:
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF files are accepted.")

    content = await file.read()
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Uploaded file is empty.")
    if len(content) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File is larger than {config.MAX_UPLOAD_MB} MB.",
        )
    if not content.startswith(b"%PDF"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "File is not a valid PDF.")

    document_id = f"doc_{uuid.uuid4().hex}"
    _documents[document_id] = {
        "filename": filename,
        "created_at": _now(),
        "will_fail": "fail" in filename.lower(),
    }
    return _document_view(document_id)


@app.get("/api/documents/{document_id}", response_model=DocumentResponse)
def get_document(document_id: str) -> DocumentResponse:
    if document_id not in _documents:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    return _document_view(document_id)


_FAKE_PASSAGES = [
    (3, "[MOCK] The proposed method combines a retriever with a generator to ground answers in source text."),
    (5, "[MOCK] Experiments on three benchmark datasets show consistent improvement over the baseline."),
    (7, "[MOCK] We observe that retrieval quality strongly affects the faithfulness of generated answers."),
    (9, "[MOCK] Limitations include sensitivity to chunk size and the cost of embedding large corpora."),
    (11, "[MOCK] Future work will explore multilingual papers and figure understanding."),
]


@app.post("/api/ask", response_model=AskResponse)
def ask(body: AskRequest) -> AskResponse:
    if body.document_id not in _documents:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    doc = _document_view(body.document_id)
    if doc.status != DocumentStatus.READY:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Document is not ready (status: {doc.status.value}).",
        )

    sources = [
        SourceReference(
            chunk_id=f"{body.document_id}_p{page}_c{i}",
            page=page,
            text=text,
            score=round(0.9 - 0.1 * i, 2),
        )
        for i, (page, text) in enumerate(_FAKE_PASSAGES[: body.top_k])
    ]
    pages = ", ".join(str(s.page) for s in sources)
    return AskResponse(
        document_id=body.document_id,
        question=body.question,
        answer=(
            f"[MOCK ANSWER - not generated by an LLM] You asked: '{body.question}'. "
            f"A real answer would be based on the passages from pages {pages}."
        ),
        sources=sources,
        mock=True,
    )
