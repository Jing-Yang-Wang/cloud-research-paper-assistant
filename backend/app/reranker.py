"""Cross-Encoder reranking (step 5b of the RAG pipeline).

    question --VectorStore.search()--> top 10 candidates --rerank()--> top 4 to the LLM

The vector search compares two separately computed embeddings, which is fast but
coarse. A cross-encoder reads the question and one chunk TOGETHER and outputs a
relevance score, which ranks much better but is too slow to run over a whole paper.
So we let the vector search pick 10 candidates and the cross-encoder re-order them.

Model: cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (multilingual incl. Chinese and
English, Apache-2.0, ~118M parameters), run locally on CPU with onnxruntime and the
`tokenizers` library. Both already come with chromadb, so no PyTorch is needed and
the model fits next to the rest of the backend on the t3.small EC2 instance.

Two scores are kept apart:
    SearchResult.score        = vector (cosine) similarity from ChromaDB, unchanged
    SearchResult.rerank_score = cross-encoder relevance, sigmoid(logit) in [0, 1]

If the reranker cannot be loaded or fails while scoring, rerank_results() falls back
to the original vector order (top-k by vector similarity), so asking still works.
"""

import logging
import math
import threading
from dataclasses import replace
from typing import Protocol

from app import config
from app.vector_store import SearchResult

logger = logging.getLogger("backend")


class RerankerError(Exception):
    """The reranker model could not be loaded or could not score the candidates."""


class Reranker(Protocol):
    def score(self, query: str, texts: list[str]) -> list[float]: ...


class CrossEncoderReranker:
    """Cross-encoder in ONNX format. Load once at start-up and reuse for every question."""

    def __init__(self, model_name: str = config.RERANKER_MODEL,
                 onnx_file: str = config.RERANKER_ONNX_FILE,
                 cache_dir: str = config.RERANKER_MODEL_DIR,
                 max_length: int = config.RERANKER_MAX_LENGTH):
        try:
            import onnxruntime as ort
            from huggingface_hub import hf_hub_download
            from tokenizers import Tokenizer

            # downloaded once into RERANKER_MODEL_DIR, later starts read the local copy
            model_path = hf_hub_download(model_name, onnx_file, cache_dir=cache_dir)
            tokenizer_path = hf_hub_download(model_name, "tokenizer.json", cache_dir=cache_dir)

            self._tokenizer = Tokenizer.from_file(tokenizer_path)
            self._tokenizer.enable_truncation(max_length=max_length)  # question + chunk together
            pad_token = next((t for t in ("<pad>", "[PAD]") if self._tokenizer.token_to_id(t) is not None),
                             None)
            if pad_token is None:
                raise RerankerError("tokenizer has no padding token")
            self._tokenizer.enable_padding(pad_id=self._tokenizer.token_to_id(pad_token),
                                           pad_token=pad_token)

            options = ort.SessionOptions()
            options.intra_op_num_threads = config.RERANKER_THREADS
            self._session = ort.InferenceSession(model_path, sess_options=options,
                                                 providers=["CPUExecutionProvider"])
            self._input_names = {i.name for i in self._session.get_inputs()}
        except RerankerError:
            raise
        except Exception as exc:  # missing file, no network, corrupt model, ...
            raise RerankerError(f"could not load reranker {model_name}/{onnx_file}: {exc}") from exc
        self._lock = threading.Lock()  # one scoring call at a time keeps memory predictable
        self.model_name = model_name

    def score(self, query: str, texts: list[str]) -> list[float]:
        """Relevance of each text to the query, sigmoid(logit) in [0, 1], same order as texts."""
        import numpy as np

        if not texts:
            return []
        encodings = self._tokenizer.encode_batch([(query, text) for text in texts])
        inputs = {
            "input_ids": np.array([e.ids for e in encodings], dtype=np.int64),
            "attention_mask": np.array([e.attention_mask for e in encodings], dtype=np.int64),
            "token_type_ids": np.array([e.type_ids for e in encodings], dtype=np.int64),
        }
        inputs = {name: value for name, value in inputs.items() if name in self._input_names}
        with self._lock:
            logits = self._session.run(None, inputs)[0]
        return [1.0 / (1.0 + math.exp(-float(row[0]))) for row in np.asarray(logits).reshape(len(texts), -1)]


def load_reranker() -> Reranker | None:
    """Create the reranker once at start-up. None = disabled or failed (vector order is used)."""
    if not config.RERANKER_ENABLED:
        logger.info("Reranker disabled (RERANKER_ENABLED=false), using vector search order.")
        return None
    try:
        reranker = CrossEncoderReranker()
    except RerankerError as exc:
        logger.warning("Reranker disabled, falling back to vector search order: %s", exc)
        return None
    logger.info("Reranker loaded: %s", reranker.model_name)
    return reranker


def rerank_results(reranker: Reranker | None, query: str, candidates: list[SearchResult],
                   top_k: int) -> tuple[list[SearchResult], bool]:
    """Re-order the vector-search candidates by cross-encoder score and keep top_k.

    Returns (results, reranked). On any reranker problem, returns the first top_k
    candidates in their original vector order with reranked=False.
    """
    if reranker is None or not candidates:
        return candidates[:top_k], False
    try:
        scores = reranker.score(query, [c.text for c in candidates])
        if len(scores) != len(candidates) or not all(math.isfinite(s) for s in scores):
            raise RerankerError(f"got {len(scores)} scores for {len(candidates)} candidates")
    except Exception:
        logger.exception("Reranking failed, falling back to vector search order.")
        return candidates[:top_k], False
    scored = [replace(c, rerank_score=round(s, 4)) for c, s in zip(candidates, scores)]
    # stable sort: equal reranker scores keep the vector order
    scored.sort(key=lambda c: c.rerank_score, reverse=True)
    return scored[:top_k], True


if __name__ == "__main__":
    # Before/after comparison on a real paper (downloads the reranker on first run):
    #   python -m app.reranker path/to/paper.pdf "question 1" "question 2" ...
    import sys
    import time

    from app.pdf_processing import chunk_pages, extract_pages
    from app.vector_store import VectorStore

    logging.basicConfig(level=logging.INFO)
    pdf_path, questions = sys.argv[1], sys.argv[2:]
    store = VectorStore()
    with open(pdf_path, "rb") as f:
        store.add_chunks("doc_local", chunk_pages(extract_pages(f.read()), "doc_local"))
    start = time.time()
    reranker = load_reranker()
    print(f"reranker load: {time.time() - start:.1f} s ({'ok' if reranker else 'FAILED, fallback'})")
    for q in questions:
        candidates = store.search("doc_local", q, top_k=config.RERANK_CANDIDATES)
        start = time.time()
        reranked, ok = rerank_results(reranker, q, candidates, top_k=len(candidates))
        print(f"\nQ: {q}   (rerank {(time.time() - start) * 1000:.0f} ms, reranked={ok})")
        print("  BEFORE (vector order)                   AFTER (reranker order)")
        for i, (b, a) in enumerate(zip(candidates, reranked), start=1):
            mark = " <- sent to LLM" if i <= 4 else ""
            print(f"  {i:2}. p.{b.page:<3} vec {b.score:.3f}            "
                  f"p.{a.page:<3} vec {a.score:.3f}  rerank {a.rerank_score}{mark}")
