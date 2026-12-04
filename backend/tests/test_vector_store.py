"""Tests for embeddings + ChromaDB storage + retrieval.

Uses the real local embedding model (downloaded once into backend/data/models),
so these tests also check that retrieval finds semantically related text.
"""

import pytest

from app.pdf_processing import Chunk
from app.vector_store import VectorStore

PAPER_A = [
    Chunk("docA_p1_c0", 1, "We propose a retrieval augmented generation system that answers "
                           "questions about scientific papers using retrieved passages."),
    Chunk("docA_p2_c1", 2, "The model was trained for three days on eight GPUs with a learning "
                           "rate of 0.0001 and batch size 64."),
    Chunk("docA_p4_c2", 4, "Our experiments show the system improves answer accuracy by twelve "
                           "percent compared with the baseline."),
    Chunk("docA_p5_c3", 5, "Limitations: the approach does not handle figures or tables."),
]
PAPER_B = [
    Chunk("docB_p1_c0", 1, "Hardware details: the cluster has eight GPUs and training took days."),
]


@pytest.fixture
def store(tmp_path):
    vs = VectorStore(persist_dir=str(tmp_path / "chroma"))
    vs.add_chunks("docA", PAPER_A)
    vs.add_chunks("docB", PAPER_B)
    return vs


def test_search_finds_relevant_chunk_with_page(store):
    results = store.search("docA", "How long did training take and on what hardware?", top_k=2)
    assert results[0].chunk_id == "docA_p2_c1"
    assert results[0].page == 2
    assert results[0].text == PAPER_A[1].text  # original chunk text is returned


def test_search_other_question(store):
    results = store.search("docA", "What are the weaknesses of the method?", top_k=1)
    assert results[0].page == 5


def test_scores_sorted_and_in_range(store):
    results = store.search("docA", "accuracy improvement", top_k=4)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 <= s <= 1.0 for s in scores)


def test_search_only_returns_chunks_of_that_document(store):
    results = store.search("docA", "eight GPUs training days", top_k=4)
    assert all(r.chunk_id.startswith("docA_") for r in results)
    assert [r.chunk_id for r in store.search("docB", "GPUs", top_k=4)] == ["docB_p1_c0"]


def test_top_k_larger_than_document(store):
    assert len(store.search("docA", "anything", top_k=10)) == len(PAPER_A)


def test_add_same_document_again_replaces_chunks(store):
    store.add_chunks("docA", PAPER_A[:2])
    assert store.count("docA") == 2
    assert store.count("docB") == 1


def test_delete_document(store):
    store.delete_document("docA")
    assert store.count("docA") == 0
    assert store.search("docA", "anything", top_k=3) == []
    assert store.count("docB") == 1


def test_data_persists_on_disk(store, tmp_path):
    reopened = VectorStore(persist_dir=str(tmp_path / "chroma"))
    assert reopened.count("docA") == len(PAPER_A)
