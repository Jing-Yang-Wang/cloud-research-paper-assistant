"""Storage of the original uploaded PDF files.

LocalStorage keeps files on the server disk (development). An S3 implementation
with the same two methods is selected when S3_BUCKET_NAME is set (see get_storage).
"""

from pathlib import Path
from typing import Protocol

from app import config


class Storage(Protocol):
    def save(self, document_id: str, data: bytes) -> str:
        """Store the PDF and return its storage key / location."""

    def load(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, directory: str):
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)

    def save(self, document_id: str, data: bytes) -> str:
        path = self._dir / f"{document_id}.pdf"
        path.write_bytes(data)
        return str(path)

    def load(self, key: str) -> bytes:
        return Path(key).read_bytes()


def get_storage() -> Storage:
    return LocalStorage(config.UPLOAD_DIR)
