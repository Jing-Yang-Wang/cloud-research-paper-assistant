"""Settings read from environment variables (or a local, git-ignored .env file)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

APP_VERSION = "0.1.0"

# Comma-separated list of allowed frontend origins, e.g. "http://localhost:5173".
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

_BACKEND_DIR = Path(__file__).resolve().parent.parent

# Vector store (ChromaDB, stored on local disk) and the local embedding model files.
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", str(_BACKEND_DIR / "data" / "chroma"))
EMBEDDING_MODEL_DIR = os.getenv("EMBEDDING_MODEL_DIR", str(_BACKEND_DIR / "data" / "models"))

# Document records (SQLite file) and uploaded PDFs when S3 is not configured.
DOCUMENTS_DB_PATH = os.getenv("DOCUMENTS_DB_PATH", str(_BACKEND_DIR / "data" / "documents.db"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", str(_BACKEND_DIR / "data" / "uploads"))

# Amazon S3 for uploaded PDFs. Empty bucket name = use the local UPLOAD_DIR instead.
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
S3_PREFIX = os.getenv("S3_PREFIX", "uploads/")
AWS_REGION = os.getenv("AWS_REGION", "us-east-2")

# LLM (Google Gemini API). The key lives only in backend/.env or the server environment.
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
# Used when LLM_MODEL is unavailable, overloaded or times out. Empty = no fallback.
LLM_FALLBACK_MODEL = os.getenv("LLM_FALLBACK_MODEL", "gemini-3.5-flash")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))

# Cross-encoder reranker (app/reranker.py): ChromaDB returns RERANK_CANDIDATES chunks, the
# reranker re-orders them and the best top_k (default 4) go to the LLM. If the model cannot
# be loaded or fails, the original vector search order is used instead.
RERANKER_ENABLED = os.getenv("RERANKER_ENABLED", "true").strip().lower() in ("1", "true", "yes")
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
RERANKER_ONNX_FILE = os.getenv("RERANKER_ONNX_FILE", "onnx/model.onnx")
RERANKER_MODEL_DIR = os.getenv("RERANKER_MODEL_DIR", str(_BACKEND_DIR / "data" / "models" / "reranker"))
RERANKER_MAX_LENGTH = int(os.getenv("RERANKER_MAX_LENGTH", "512"))  # tokens of question + chunk
RERANKER_THREADS = int(os.getenv("RERANKER_THREADS", "2"))  # t3.small has 2 vCPUs
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "10"))

# Mock only: seconds a document stays "processing" before it becomes "ready".
MOCK_PROCESSING_SECONDS = float(os.getenv("MOCK_PROCESSING_SECONDS", "3"))
