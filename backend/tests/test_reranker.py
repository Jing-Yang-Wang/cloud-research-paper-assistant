"""Tests for the cross-encoder reranker. No model download: fake rerankers and a fake
ONNX session; the score() plumbing uses a real (tiny, in-memory) tokenizer."""

import math

import numpy as np
import pytest
from tokenizers import Tokenizer, models, pre_tokenizers, processors

from app import reranker as reranker_module
from app.reranker import CrossEncoderReranker, RerankerError, load_reranker, rerank_results
from app.vector_store import SearchResult

# vector order: p1 (0.80) > p2 (0.70) > p3 (0.60) > p4 (0.50) > p5 (0.40)
CANDIDATES = [
    SearchResult("d_p1_c0", 1, "Introduction to the system.", 0.80),
    SearchResult("d_p2_c1", 2, "Related work on retrieval.", 0.70),
    SearchResult("d_p3_c2", 3, "The model was trained on eight GPUs.", 0.60),
    SearchResult("d_p4_c3", 4, "Results and accuracy.", 0.50),
    SearchResult("d_p5_c4", 5, "Training used eight GPUs for three days.", 0.40),
]


class KeywordReranker:
    """Fake cross-encoder: relevance = share of question words found in the text."""

    def __init__(self):
        self.calls = []

    def score(self, query, texts):
        self.calls.append((query, list(texts)))
        words = set(query.lower().replace("?", "").split())
        return [len(words & set(t.lower().replace(".", "").split())) / len(words) for t in texts]


class BrokenReranker:
    def score(self, query, texts):
        raise RuntimeError("onnxruntime exploded")


class WrongLengthReranker:
    def score(self, query, texts):
        return [0.5]


def test_rerank_reorders_and_keeps_top_k():
    results, reranked = rerank_results(KeywordReranker(), "How many GPUs were used for training?",
                                       CANDIDATES, top_k=2)
    assert reranked is True
    # the two GPU chunks move to the top although their vector scores were lower
    assert [r.page for r in results] == [5, 3]
    assert results[0].rerank_score >= results[1].rerank_score


def test_rerank_keeps_vector_score_separate():
    results, _ = rerank_results(KeywordReranker(), "eight GPUs", CANDIDATES, top_k=5)
    by_id = {c.chunk_id: c for c in CANDIDATES}
    for r in results:
        assert r.score == by_id[r.chunk_id].score  # vector similarity unchanged
        assert r.rerank_score is not None          # reranker score in its own field
    assert all(c.rerank_score is None for c in CANDIDATES)  # inputs are not modified


def test_equal_rerank_scores_keep_vector_order():
    class Flat:
        def score(self, query, texts):
            return [0.3] * len(texts)

    results, _ = rerank_results(Flat(), "q", CANDIDATES, top_k=5)
    assert [r.page for r in results] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("broken", [BrokenReranker(), WrongLengthReranker(), None])
def test_fallback_to_vector_top_k(broken):
    results, reranked = rerank_results(broken, "q", CANDIDATES, top_k=4)
    assert reranked is False
    assert results == CANDIDATES[:4]  # original vector top 4, unchanged
    assert all(r.rerank_score is None for r in results)


def test_no_candidates():
    assert rerank_results(KeywordReranker(), "q", [], top_k=4) == ([], False)


def test_load_reranker_returns_none_when_model_cannot_be_loaded(monkeypatch):
    def no_network(*args, **kwargs):
        raise OSError("no network")

    monkeypatch.setattr("huggingface_hub.hf_hub_download", no_network)
    with pytest.raises(RerankerError, match="no network"):
        CrossEncoderReranker(model_name="some/model", cache_dir="/nonexistent")
    assert load_reranker() is None  # start-up continues, vector order is used


def test_load_reranker_disabled(monkeypatch):
    monkeypatch.setattr(reranker_module.config, "RERANKER_ENABLED", False)
    assert load_reranker() is None


def tiny_tokenizer():
    vocab = {"<pad>": 0, "<s>": 1, "</s>": 2, "<unk>": 3, "gpus": 4, "eight": 5, "intro": 6}
    tok = Tokenizer(models.WordLevel(vocab, unk_token="<unk>"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.post_processor = processors.TemplateProcessing(
        single="<s> $A </s>", pair="<s> $A </s> </s> $B </s>",
        special_tokens=[("<s>", 1), ("</s>", 2)])
    tok.enable_padding(pad_id=0, pad_token="<pad>")
    return tok


class FakeSession:
    """Mimics an XLM-R cross-encoder ONNX graph: inputs input_ids + attention_mask, output (n, 1)."""

    def __init__(self):
        self.feeds = None

    def run(self, output_names, feeds):
        self.feeds = feeds
        # logit = number of "gpus" tokens - 1
        return [((feeds["input_ids"] == 4).sum(axis=1, keepdims=True) - 1).astype(np.float32)]


def test_cross_encoder_score_plumbing():
    ce = CrossEncoderReranker.__new__(CrossEncoderReranker)  # skip model download
    ce._tokenizer = tiny_tokenizer()
    ce._session = FakeSession()
    ce._input_names = {"input_ids", "attention_mask"}
    import threading
    ce._lock = threading.Lock()

    scores = ce.score("gpus", ["intro", "eight gpus", "gpus gpus"])
    sigmoid = lambda x: 1 / (1 + math.exp(-x))  # noqa: E731
    assert scores == pytest.approx([sigmoid(0), sigmoid(1), sigmoid(2)])
    # only the inputs the model declares are sent, as a padded int64 batch
    assert set(ce._session.feeds) == {"input_ids", "attention_mask"}
    assert ce._session.feeds["input_ids"].dtype == np.int64
    assert ce._session.feeds["input_ids"].shape[0] == 3
    assert ce.score("gpus", []) == []
