"""Embeddings + vector store + retrieval (steps 3-5 of the RAG pipeline).

    [Chunk] --add_chunks()--> embeddings stored in ChromaDB
    question --search()--> top-k most similar chunks of one document

Embeddings: ChromaDB's built-in all-MiniLM-L6-v2 model (384 dimensions), run
locally on CPU with onnxruntime. Free, no API key, ~80 MB model downloaded once
(SHA256-checked) into EMBEDDING_MODEL_DIR. See docs/rag-pipeline.md for the
trade-off against an external embedding API.

All documents share one collection; every chunk stores its document_id and page
as metadata, and searches are filtered by document_id.
"""

from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from app import config
from app.pdf_processing import Chunk

COLLECTION_NAME = "paper_chunks"
ADD_BATCH_SIZE = 64


@dataclass
class SearchResult:
    chunk_id: str
    page: int
    text: str
    score: float  # cosine similarity in [0, 1] for this model, higher = more relevant
    rerank_score: float | None = None  # cross-encoder relevance (app/reranker.py); None = not reranked


def local_embedding_function(model_dir: str = config.EMBEDDING_MODEL_DIR) -> ONNXMiniLM_L6_V2:
    """Chroma's default model, but stored in our data folder instead of ~/.cache."""
    ef = ONNXMiniLM_L6_V2()
    ef.DOWNLOAD_PATH = Path(model_dir) / ONNXMiniLM_L6_V2.MODEL_NAME
    return ef


class VectorStore:
    def __init__(self, persist_dir: str = config.CHROMA_PERSIST_DIR, embedding_function=None):
        self._client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_function or local_embedding_function(),
            configuration={"hnsw": {"space": "cosine"}},
        )

    def add_chunks(self, document_id: str, chunks: list[Chunk]) -> None:
        """Embed and store the chunks of one document (replaces any earlier version)."""
        self.delete_document(document_id)
        for i in range(0, len(chunks), ADD_BATCH_SIZE):
            batch = chunks[i:i + ADD_BATCH_SIZE]
            self._collection.add(
                ids=[c.chunk_id for c in batch],
                documents=[c.text for c in batch],
                metadatas=[{"document_id": document_id, "page": c.page} for c in batch],
            )

    def search(self, document_id: str, question: str, top_k: int = 4) -> list[SearchResult]:
        """Return the top_k chunks of this document most similar to the question."""
        result = self._collection.query(
            query_texts=[question],
            n_results=top_k,
            where={"document_id": document_id},
            include=["documents", "metadatas", "distances"],
        )
        return [
            SearchResult(
                chunk_id=chunk_id,
                page=int(meta["page"]),
                text=text,
                score=round(max(0.0, 1.0 - distance), 4),  # cosine distance -> similarity
            )
            for chunk_id, text, meta, distance in zip(
                result["ids"][0], result["documents"][0],
                result["metadatas"][0], result["distances"][0],
            )
        ]

    def count(self, document_id: str) -> int:
        return len(self._collection.get(where={"document_id": document_id}, include=[])["ids"])

    def delete_document(self, document_id: str) -> None:
        self._collection.delete(where={"document_id": document_id})


if __name__ == "__main__":
    # Manual check on a real paper:
    #   python -m app.vector_store path/to/paper.pdf "question 1" "question 2" ...
    import sys
    import time

    from app.pdf_processing import chunk_pages, extract_pages

    pdf_path, questions = sys.argv[1], sys.argv[2:]
    store = VectorStore()
    with open(pdf_path, "rb") as f:
        chunks = chunk_pages(extract_pages(f.read()), document_id="doc_local")
    start = time.time()
    store.add_chunks("doc_local", chunks)
    print(f"indexed {len(chunks)} chunks in {time.time() - start:.1f} s")
    for q in questions:
        start = time.time()
        results = store.search("doc_local", q, top_k=3)
        print(f"\nQ: {q}   ({(time.time() - start) * 1000:.0f} ms)")
        for r in results:
            print(f"  page {r.page}  score {r.score:.3f}  {r.text[:110]}...")
