"""Settings read from environment variables (or a local, git-ignored .env file)."""

import os

from dotenv import load_dotenv

load_dotenv()

APP_VERSION = "0.1.0"

# Comma-separated list of allowed frontend origins, e.g. "http://localhost:5173".
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

# Mock only: seconds a document stays "processing" before it becomes "ready".
MOCK_PROCESSING_SECONDS = float(os.getenv("MOCK_PROCESSING_SECONDS", "3"))
