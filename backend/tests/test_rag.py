"""Tests for the RAG answer step. No real LLM call: a fake LLM records the prompt."""

from types import SimpleNamespace

import pytest
from google.genai import errors

from app.rag import (
    NO_SOURCES_ANSWER,
    SYSTEM_INSTRUCTION,
    TRANSLATE_INSTRUCTION,
    GeminiLLM,
    LLMError,
    answer_question,
    build_prompt,
    needs_translation,
)
from app.vector_store import SearchResult

SOURCES = [
    SearchResult("d_p3_c4", 3, "The model was trained on eight GPUs for three days.", 0.71),
    SearchResult("d_p7_c9", 7, "Training used a learning rate of 0.0001.", 0.55),
]


class FakeStore:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def search(self, document_id, question, top_k=4):
        self.calls.append((document_id, question, top_k))
        return self.results[:top_k]


class FakeLLM:
    def __init__(self, answer="Eight GPUs for three days [p. 3]."):
        self.answer = answer
        self.calls = []

    def generate(self, system_instruction, prompt):
        self.calls.append((system_instruction, prompt))
        return self.answer


def test_build_prompt_contains_numbered_excerpts_with_pages_and_question():
    prompt = build_prompt("How was the model trained?", SOURCES)
    assert "[Excerpt 1 | page 3]\nThe model was trained on eight GPUs" in prompt
    assert "[Excerpt 2 | page 7]\nTraining used a learning rate" in prompt
    assert prompt.endswith("Question: How was the model trained?")


def test_system_instruction_requires_grounding_and_citations():
    assert "ONLY" in SYSTEM_INSTRUCTION
    assert "[p. 3]" in SYSTEM_INSTRUCTION
    assert "do not contain" in SYSTEM_INSTRUCTION


def test_answer_question_returns_llm_answer_and_retrieved_sources():
    store, llm = FakeStore(SOURCES), FakeLLM()
    result = answer_question(store, llm, "d", "How was the model trained?", top_k=2)

    assert store.calls == [("d", "How was the model trained?", 2)]
    assert result.answer == "Eight GPUs for three days [p. 3]."
    assert result.sources == SOURCES  # sources are the retrieved chunks, not LLM text
    system, prompt = llm.calls[0]
    assert system == SYSTEM_INSTRUCTION
    assert "eight GPUs" in prompt


class TranslatingFakeLLM(FakeLLM):
    def generate(self, system_instruction, prompt):
        self.calls.append((system_instruction, prompt))
        if system_instruction == TRANSLATE_INSTRUCTION:
            return "Why does OMPL not include collision checking?"
        return "因为 OMPL 不表示机器人和工作空间 [p. 4]。"


def test_needs_translation():
    assert needs_translation("OMPL 为什么不包含碰撞检测？")
    assert not needs_translation("Why does OMPL not include collision checking? (v1.0, 50%)")


def test_non_english_question_is_translated_for_retrieval_only():
    store, llm = FakeStore(SOURCES), TranslatingFakeLLM()
    result = answer_question(store, llm, "d", "OMPL 为什么不包含碰撞检测？")

    # retrieval uses the English translation
    assert store.calls[0][1] == "Why does OMPL not include collision checking?"
    assert result.search_query == "Why does OMPL not include collision checking?"
    # the answer prompt keeps the original question, so the answer is in Chinese
    assert llm.calls[0][0] == TRANSLATE_INSTRUCTION
    assert llm.calls[1][1].endswith("Question: OMPL 为什么不包含碰撞检测？")
    assert result.answer.startswith("因为")


def test_english_question_is_not_translated():
    store, llm = FakeStore(SOURCES), FakeLLM()
    result = answer_question(store, llm, "d", "How was the model trained?")
    assert len(llm.calls) == 1  # only the answer call
    assert result.search_query == "How was the model trained?"


def test_no_sources_skips_llm():
    llm = FakeLLM()
    result = answer_question(FakeStore([]), llm, "d", "anything")
    assert result.answer == NO_SOURCES_ANSWER
    assert result.sources == []
    assert llm.calls == []


def test_gemini_requires_api_key():
    with pytest.raises(LLMError, match="LLM_API_KEY"):
        GeminiLLM(api_key="")


def make_gemini(fake_generate, model="main-model", fallback_model="backup-model"):
    # creating the client makes no network call
    llm = GeminiLLM(api_key="test-key-not-real", model=model, fallback_model=fallback_model)
    llm._client = SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate))
    return llm


def test_gemini_returns_stripped_text_and_sends_system_instruction():
    seen = {}

    def fake_generate(model, contents, config):
        seen.update(model=model, contents=contents, config=config)
        return SimpleNamespace(text="  An answer [p. 2].  \n")

    assert make_gemini(fake_generate).generate("SYSTEM", "PROMPT") == "An answer [p. 2]."
    assert seen["contents"] == "PROMPT"
    assert seen["config"].system_instruction == "SYSTEM"


def test_gemini_rate_limit_error_is_readable():
    def fake_generate(**kwargs):
        raise errors.ClientError(429, {"error": {"message": "quota", "status": "RESOURCE_EXHAUSTED"}})

    with pytest.raises(LLMError, match="rate limit"):
        make_gemini(fake_generate).generate("S", "P")


def test_gemini_other_api_error():
    def fake_generate(**kwargs):
        raise errors.ClientError(400, {"error": {"message": "API key not valid", "status": "INVALID_ARGUMENT"}})

    with pytest.raises(LLMError, match="API key not valid"):
        make_gemini(fake_generate).generate("S", "P")


def overloaded(model):
    return errors.ServerError(503, {"error": {"message": f"{model} busy", "status": "UNAVAILABLE"}})


def test_gemini_uses_fallback_model_when_main_is_overloaded():
    tried = []

    def fake_generate(model, contents, config):
        tried.append(model)
        if model == "main-model":
            raise overloaded(model)
        return SimpleNamespace(text="fallback answer")

    llm = make_gemini(fake_generate)
    assert llm.generate("S", "P") == "fallback answer"
    assert tried == ["main-model", "backup-model"]
    assert llm.last_model == "backup-model"


def test_gemini_timeout_also_uses_fallback():
    def fake_generate(model, contents, config):
        if model == "main-model":
            raise errors.ServerError(504, {"error": {"message": "Deadline expired", "status": "DEADLINE_EXCEEDED"}})
        return SimpleNamespace(text="ok")

    llm = make_gemini(fake_generate)
    assert llm.generate("S", "P") == "ok"
    assert llm.last_model == "backup-model"


def test_gemini_both_models_overloaded():
    def fake_generate(model, contents, config):
        raise overloaded(model)

    with pytest.raises(LLMError, match="overloaded"):
        make_gemini(fake_generate).generate("S", "P")


def test_gemini_no_fallback_for_other_errors():
    tried = []

    def fake_generate(model, contents, config):
        tried.append(model)
        raise errors.ClientError(400, {"error": {"message": "bad request", "status": "INVALID_ARGUMENT"}})

    with pytest.raises(LLMError, match="bad request"):
        make_gemini(fake_generate).generate("S", "P")
    assert tried == ["main-model"]


def test_gemini_without_fallback_model():
    tried = []

    def fake_generate(model, contents, config):
        tried.append(model)
        raise overloaded(model)

    with pytest.raises(LLMError, match="overloaded"):
        make_gemini(fake_generate, fallback_model="").generate("S", "P")
    assert tried == ["main-model"]


def test_gemini_empty_response():
    with pytest.raises(LLMError, match="empty"):
        make_gemini(lambda **kwargs: SimpleNamespace(text=None)).generate("S", "P")
