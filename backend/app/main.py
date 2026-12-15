"""REAL backend: the API of docs/api-contract.md backed by the RAG pipeline.

Same endpoints and JSON shapes as the mock (app/mock_main.py), with "mock": false.

    POST /api/documents  -> validate, store PDF, create record (processing),
                            then process in the background:
                            extract pages -> chunk -> embed + store in ChromaDB -> ready
                            (any PDFProcessingError -> failed with the reason)
    GET  /api/documents/{id} -> record from SQLite
    POST /api/ask        -> retrieve 10 chunks -> rerank -> top-k + Gemini answer + source references

Run (from backend/):  uvicorn app.main:app --port 8000
"""

import logging
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.documents import DocumentRecord, DocumentRepository
from app.pdf_processing import PDFProcessingError, chunk_pages, extract_pages
from app.rag import LLM, GeminiLLM, LLMError, answer_question
from app.reranker import Reranker, load_reranker
from app.schemas import (
    AskRequest,
    AskResponse,
    DocumentResponse,
    DocumentStatus,
    HealthResponse,
    SourceReference,
)
from app.storage import Storage, StorageError, get_storage
from app.uploads import read_pdf_upload
from app.vector_store import VectorStore

logger = logging.getLogger("backend")


class Services:
    """Everything the endpoints need. Tests replace these with temporary/fake versions."""

    def __init__(self, documents: DocumentRepository, store: VectorStore,
                 storage: Storage, llm: LLM | None, reranker: Reranker | None = None):
        self.documents = documents
        self.store = store
        self.storage = storage
        self.llm = llm  # None when LLM_API_KEY is missing: upload works, asking returns 503
        self.reranker = reranker  # None = disabled or failed to load: vector search order


def default_services() -> Services:
    try:
        llm = GeminiLLM()
    except LLMError as exc:
        logger.warning("LLM disabled: %s", exc)
        llm = None
    return Services(
        documents=DocumentRepository(config.DOCUMENTS_DB_PATH),
        store=VectorStore(),
        storage=get_storage(),
        llm=llm,
        reranker=load_reranker(),  # loaded once at start-up, shared by all requests
    )


def create_app(services_factory=default_services) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.services = services_factory()
        yield

    app = FastAPI(title="Research Paper Assistant API", version=config.APP_VERSION,
                  lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def services(request: Request) -> Services:
        return request.app.state.services

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", mock=False, version=config.APP_VERSION)

    @app.post("/api/documents", response_model=DocumentResponse,
              status_code=status.HTTP_202_ACCEPTED)
    async def upload_document(request: Request, background: BackgroundTasks,
                              file: UploadFile = File(...)) -> DocumentResponse:
        filename, content = await read_pdf_upload(file)
        svc = services(request)
        record = svc.documents.create(filename)
        background.add_task(process_document, svc, record.document_id, content)
        return to_response(record)

    @app.get("/api/documents/{document_id}", response_model=DocumentResponse)
    def get_document(request: Request, document_id: str) -> DocumentResponse:
        record = services(request).documents.get(document_id)
        if record is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
        return to_response(record)

    @app.post("/api/ask", response_model=AskResponse)
    def ask(request: Request, body: AskRequest) -> AskResponse:
        svc = services(request)
        record = svc.documents.get(body.document_id)
        if record is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
        if record.status != DocumentStatus.READY:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"Document is not ready (status: {record.status.value}).")
        if svc.llm is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                                "LLM is not configured on the server (LLM_API_KEY missing).")
        try:
            result = answer_question(svc.store, svc.llm, body.document_id,
                                     body.question, top_k=body.top_k, reranker=svc.reranker)
        except LLMError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

        return AskResponse(
            document_id=body.document_id,
            question=body.question,
            answer=result.answer,
            sources=[SourceReference(chunk_id=s.chunk_id, page=s.page, text=s.text,
                                     score=s.score, rerank_score=s.rerank_score)
                     for s in result.sources],
            mock=False,
        )

    return app


def process_document(svc: Services, document_id: str, content: bytes) -> None:
    """Background job: store the PDF, then extract, chunk and index it."""
    try:
        svc.documents.set_storage_key(document_id, svc.storage.save(document_id, content))
        pages = extract_pages(content)
        chunks = chunk_pages(pages, document_id)
        svc.store.add_chunks(document_id, chunks)
        svc.documents.mark_ready(document_id, page_count=len(pages), chunk_count=len(chunks))
    except PDFProcessingError as exc:
        svc.documents.mark_failed(document_id, str(exc))
    except StorageError:
        logger.exception("Storing the PDF failed for %s", document_id)
        svc.documents.mark_failed(document_id, "Could not store the uploaded PDF (storage error).")
    except Exception:
        logger.exception("Processing failed for %s", document_id)
        svc.documents.mark_failed(document_id, "Internal error while processing the PDF.")


def to_response(record: DocumentRecord) -> DocumentResponse:
    return DocumentResponse(
        document_id=record.document_id,
        filename=record.filename,
        status=record.status,
        page_count=record.page_count,
        chunk_count=record.chunk_count,
        error=record.error,
        created_at=record.created_at,
        updated_at=record.updated_at,
        mock=False,
    )


app = create_app()
