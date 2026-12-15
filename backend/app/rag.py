"""Question answering over one paper (step 6 of the RAG pipeline).

    question --VectorStore.search()--> top 10 chunks --reranker--> top-k chunks
             --build_prompt()--> LLM --> answer
    returned together with the chunks (page + original text) as source references.

The LLM is told to answer ONLY from the given excerpts and to cite pages, and to
say so when the excerpts do not contain the answer. The sources returned to the
user are the retrieved chunks themselves, never text written by the LLM.
"""

from dataclasses import dataclass
from typing import Protocol

from app import config
from app.reranker import Reranker, rerank_results
from app.vector_store import SearchResult, VectorStore

SYSTEM_INSTRUCTION = """\
You are a research assistant answering questions about ONE scientific paper.
Use ONLY the numbered excerpts from the paper given in the user message.
Rules:
- Cite the page of every fact you use, like [p. 3].
- If the excerpts do not contain the answer, say that the provided excerpts of the
  paper do not contain this information. Do not use outside knowledge and do not guess.
- Be concise: at most about 150 words.
- Answer in the same language as the question."""

NO_SOURCES_ANSWER = "No relevant text was found in this document for the question."

TRANSLATE_INSTRUCTION = """\
Translate the user's question about a scientific paper into English.
Keep technical terms, names and abbreviations unchanged.
Output only the English question, nothing else."""


class LLMError(Exception):
    """The LLM call failed (invalid key, rate limit, network, blocked response, ...)."""


class LLM(Protocol):
    def generate(self, system_instruction: str, prompt: str) -> str: ...


@dataclass
class RAGAnswer:
    answer: str
    sources: list[SearchResult]
    search_query: str  # text used for retrieval (English translation for non-English questions)
    reranked: bool = False  # True if sources are in reranker order, False = vector order


def needs_translation(question: str) -> bool:
    """True if the question contains non-English letters (e.g. Chinese).

    The local embedding model only understands English, so such questions are
    translated before retrieval (see docs/rag-pipeline.md, known limitations).
    """
    return any(ch.isalpha() and not ch.isascii() for ch in question)


def build_prompt(question: str, sources: list[SearchResult]) -> str:
    excerpts = "\n\n".join(
        f"[Excerpt {i} | page {s.page}]\n{s.text}" for i, s in enumerate(sources, start=1)
    )
    return f"Excerpts from the paper:\n\n{excerpts}\n\nQuestion: {question}"


def answer_question(store: VectorStore, llm: LLM, document_id: str,
                    question: str, top_k: int = 4,
                    reranker: Reranker | None = None) -> RAGAnswer:
    search_query = question
    if needs_translation(question):
        search_query = llm.generate(TRANSLATE_INSTRUCTION, question)

    if reranker is None:
        sources, reranked = store.search(document_id, search_query, top_k=top_k), False
    else:
        # more candidates from the vector search, the reranker keeps the best top_k
        # (falls back to the first top_k in vector order if reranking fails)
        candidates = store.search(document_id, search_query,
                                  top_k=max(top_k, config.RERANK_CANDIDATES))
        sources, reranked = rerank_results(reranker, search_query, candidates, top_k)
    if not sources:
        return RAGAnswer(answer=NO_SOURCES_ANSWER, sources=[], search_query=search_query)
    # the ORIGINAL question goes to the LLM, so it answers in the user's language
    answer = llm.generate(SYSTEM_INSTRUCTION, build_prompt(question, sources))
    return RAGAnswer(answer=answer, sources=sources, search_query=search_query,
                     reranked=reranked)


class GeminiLLM:
    """LLM implementation using the Google Gen AI SDK (Gemini API).

    Free-tier models are sometimes retired for new users (HTTP 404), fail on the
    server (500), are overloaded (503) or time out (504). On those errors the
    request is retried once with the fallback model. `last_model` records which
    model produced the last answer.
    """

    FALLBACK_CODES = {404, 500, 503, 504}

    def __init__(self, api_key: str = config.LLM_API_KEY, model: str = config.LLM_MODEL,
                 fallback_model: str = config.LLM_FALLBACK_MODEL,
                 temperature: float = config.LLM_TEMPERATURE):
        if not api_key:
            raise LLMError("LLM_API_KEY is not set (put it in backend/.env).")
        from google import genai  # imported here so tests without the SDK still run
        from google.genai import types

        # The SDK by default retries 5 times with exponential back-off (minutes per
        # question when a model is overloaded). Disable that: switching to the fallback
        # model is our single retry, so the worst case is about 2 x LLM_TIMEOUT_SECONDS.
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(config.LLM_TIMEOUT_SECONDS * 1000),  # ms per request
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self._models = [model] + ([fallback_model] if fallback_model and fallback_model != model else [])
        self._temperature = temperature
        self.last_model: str | None = None

    def generate(self, system_instruction: str, prompt: str) -> str:
        from google.genai import errors, types

        for i, model in enumerate(self._models):
            is_last = i == len(self._models) - 1
            try:
                response = self._client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=self._temperature,
                    ),
                )
            except errors.APIError as exc:
                if exc.code in self.FALLBACK_CODES and not is_last:
                    continue  # try the fallback model
                if exc.code == 429:
                    raise LLMError("LLM rate limit reached, please try again in a minute.") from exc
                if exc.code in (503, 504):
                    raise LLMError("LLM is overloaded right now, please try again later.") from exc
                raise LLMError(f"LLM request failed ({exc.code}): {exc.message}") from exc
            except Exception as exc:  # network errors etc.
                raise LLMError(f"LLM request failed: {exc}") from exc

            text = (response.text or "").strip()
            if not text:
                raise LLMError("LLM returned an empty response (it may have been blocked).")
            self.last_model = model
            return text


if __name__ == "__main__":
    # Manual end-to-end check with the real Gemini API (needs LLM_API_KEY in backend/.env):
    #   python -m app.rag path/to/paper.pdf "question 1" "question 2" ...
    import sys
    import time

    from app.pdf_processing import chunk_pages, extract_pages
    from app.reranker import load_reranker

    pdf_path, questions = sys.argv[1], sys.argv[2:]
    store = VectorStore()
    with open(pdf_path, "rb") as f:
        store.add_chunks("doc_local", chunk_pages(extract_pages(f.read()), "doc_local"))
    llm = GeminiLLM()
    reranker = load_reranker()
    print(f"model: {config.LLM_MODEL} (fallback: {config.LLM_FALLBACK_MODEL or 'none'})")
    for q in questions:
        start = time.time()
        result = answer_question(store, llm, "doc_local", q, reranker=reranker)
        print(f"\nQ: {q}   ({time.time() - start:.1f} s, answered by {llm.last_model})")
        if result.search_query != q:
            print(f"searched with: {result.search_query}")
        print(f"A: {result.answer}")
        print(f"sources ({'reranked' if result.reranked else 'vector order'}): " + ", ".join(
            f"p.{s.page} (vec {s.score:.2f}, rerank {s.rerank_score})" for s in result.sources))
