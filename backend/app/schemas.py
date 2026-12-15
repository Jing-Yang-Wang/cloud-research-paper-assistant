"""API request/response models shared by the mock backend and the real backend.

These models are the contract with the frontend (Member B). The real RAG
backend must return exactly the same shapes, so the frontend does not change
when the mock is replaced. See docs/api-contract.md.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    PROCESSING = "processing"  # uploaded, extraction/chunking/embedding in progress
    READY = "ready"            # indexed, questions can be asked
    FAILED = "failed"          # processing failed, see `error`


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    mock: bool = Field(description="True when served by the mock backend (fake data).")
    version: str = Field(examples=["0.1.0"])


class DocumentResponse(BaseModel):
    """Returned by POST /api/documents and GET /api/documents/{document_id}."""

    document_id: str = Field(examples=["doc_3f2a9c0e8b7d4e1fa6c5b4d3e2f1a0b9"])
    filename: str = Field(examples=["attention_is_all_you_need.pdf"])
    status: DocumentStatus
    page_count: int | None = Field(default=None, description="Known once status is ready.")
    chunk_count: int | None = Field(default=None, description="Known once status is ready.")
    error: str | None = Field(default=None, description="Set only when status is failed.")
    created_at: datetime
    updated_at: datetime
    mock: bool


class AskRequest(BaseModel):
    document_id: str
    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=10, description="Number of source chunks to return.")


class SourceReference(BaseModel):
    """One passage of the original paper used to produce the answer."""

    chunk_id: str = Field(examples=["doc_3f2a..._p3_c1"])
    page: int = Field(ge=1, description="1-based page number in the original PDF.")
    text: str = Field(description="Original text of the chunk, copied from the PDF.")
    score: float = Field(description="Vector (embedding) similarity from retrieval, higher is "
                                     "more relevant (0-1). Not changed by the reranker.")
    rerank_score: float | None = Field(
        default=None,
        description="Cross-encoder reranker relevance (0-1), higher is more relevant. Sources are "
                    "sorted by this when set; null when the reranker was not used (sources are "
                    "then in vector-similarity order).")


class AskResponse(BaseModel):
    document_id: str
    question: str
    answer: str
    sources: list[SourceReference]
    mock: bool
