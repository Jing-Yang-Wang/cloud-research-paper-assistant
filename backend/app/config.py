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

# Mock only: seconds a document stays "processing" before it becomes "ready".
MOCK_PROCESSING_SECONDS = float(os.getenv("MOCK_PROCESSING_SECONDS", "3"))
