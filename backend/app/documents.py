"""Document records (id, filename, status, counts, error) stored in SQLite.

SQLite is a single local file from the Python standard library: no database
server to run or pay for, and statuses survive a restart of the backend.
A new connection is opened per call, so background threads can use it safely.
"""

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.schemas import DocumentStatus

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    filename    TEXT NOT NULL,
    status      TEXT NOT NULL,
    page_count  INTEGER,
    chunk_count INTEGER,
    error       TEXT,
    storage_key TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
)
"""


@dataclass
class DocumentRecord:
    document_id: str
    filename: str
    status: DocumentStatus
    page_count: int | None
    chunk_count: int | None
    error: str | None
    storage_key: str | None
    created_at: datetime
    updated_at: datetime


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DocumentRepository:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db_path = db_path
        with self._connect() as conn:
            conn.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def create(self, filename: str) -> DocumentRecord:
        document_id = f"doc_{uuid.uuid4().hex}"
        now = _now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO documents (document_id, filename, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (document_id, filename, DocumentStatus.PROCESSING.value, now, now),
            )
        return self.get(document_id)

    def get(self, document_id: str) -> DocumentRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE document_id = ?", (document_id,)
            ).fetchone()
        if row is None:
            return None
        return DocumentRecord(
            document_id=row["document_id"],
            filename=row["filename"],
            status=DocumentStatus(row["status"]),
            page_count=row["page_count"],
            chunk_count=row["chunk_count"],
            error=row["error"],
            storage_key=row["storage_key"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def set_storage_key(self, document_id: str, storage_key: str) -> None:
        self._update(document_id, storage_key=storage_key)

    def mark_ready(self, document_id: str, page_count: int, chunk_count: int) -> None:
        self._update(document_id, status=DocumentStatus.READY.value,
                     page_count=page_count, chunk_count=chunk_count, error=None)

    def mark_failed(self, document_id: str, error: str) -> None:
        self._update(document_id, status=DocumentStatus.FAILED.value, error=error)

    def _update(self, document_id: str, **fields) -> None:
        fields["updated_at"] = _now()
        assignments = ", ".join(f"{name} = ?" for name in fields)  # names are fixed above
        with self._connect() as conn:
            conn.execute(
                f"UPDATE documents SET {assignments} WHERE document_id = ?",
                (*fields.values(), document_id),
            )
