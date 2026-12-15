# RAG Pipeline (backend)

Owner: Member A. This file records how the backend turns a PDF into answers,
the design choices, and real test runs.

```
PDF upload
  -> 1. extract text per page        (app/pdf_processing.py: extract_pages)   DONE
  -> 2. split pages into chunks      (app/pdf_processing.py: chunk_pages)     DONE
  -> 3. embed chunks                 (app/vector_store.py: add_chunks)        DONE
  -> 4. store vectors in ChromaDB    (app/vector_store.py: add_chunks)        DONE
  -> 5. retrieve top 10 chunks       (app/vector_store.py: search)            DONE
  -> 5b. rerank, keep top-k (4)      (app/reranker.py: rerank_results)        DONE (see backend/README.md#reranker)
  -> 6. LLM answers from the chunks  (app/rag.py: answer_question)          DONE (tested with real Gemini API)
        return answer + sources (page, text)
```

## 1. Text extraction — `extract_pages(pdf_bytes)`

- Library: PyMuPDF (`page.get_text("text")`), fast and pure-pip (no system packages).
- Cleaning (`clean_text`):
  - Unicode NFKC: LaTeX ligatures such as `ﬁ` become `fi`, otherwise a search for
    "significant" would not match `signiﬁcant`.
  - Words hyphenated at a line end are re-joined (`embed-\nding` -> `embedding`).
  - All whitespace collapsed to single spaces.
- Page numbers are **1-based** and match the page numbers of the PDF viewer.
- Pages with fewer than 20 characters (blank pages, a lone page number) are skipped.
- Errors (`PDFProcessingError`) -> document status `failed` with a readable reason:
  invalid PDF, password protected, or no extractable text (scanned PDF; OCR not supported).

## 2. Chunking — `chunk_pages(pages, document_id)`

| parameter    | value          | why |
|--------------|----------------|-----|
| `chunk_size` | 1000 characters (~200 words) | big enough for a full idea, small enough for precise retrieval |
| `overlap`    | 200 characters | a sentence cut at a boundary still appears whole in a neighbour chunk |

- Chunks are cut at word boundaries (a word is never split).
- **Chunks never cross pages.** Trade-off: a paragraph spanning two pages is split in
  two, but every chunk has exactly one correct page number for the source reference.
- `chunk_id = <document_id>_p<page>_c<index>`, e.g. `doc_3f2a..._p3_c12` (index counts
  chunks in the whole document, so ids are unique).
- Chunk text is copied from the page unchanged (after cleaning) — the source text
  shown to the user is the paper's real text.

Alternatives considered: fixed token windows (needs a tokenizer for the chosen
embedding model), sentence/section-aware splitting (more complex, PDF section
detection is unreliable). Character windows on word boundaries are simple and
good enough for this project.

## 3–5. Embeddings, vector store, retrieval — `app/vector_store.py`

**Embedding model:** ChromaDB's built-in `all-MiniLM-L6-v2` (sentence-transformers,
384-dim vectors), run locally on CPU with onnxruntime.

| option | cost | pros | cons |
|---|---|---|---|
| **local MiniLM (chosen)** | free | no API key, no network call per request, data stays on our server | small model (22M parameters), weaker ranking; ~80 MB model + onnxruntime on the server |
| external embedding API (OpenAI, Gemini, ...) | paid or rate-limited free tier | better quality | API key to manage, network latency, cost per document |

Switching later only means passing a different `embedding_function` to `VectorStore`
(and re-indexing documents, since vectors of different models are not compatible).

- The model files are downloaded once (SHA256-checked by Chroma) into
  `EMBEDDING_MODEL_DIR` (default `backend/data/models`, git-ignored), not `~/.cache`.
- **ChromaDB** `PersistentClient`, stored on local disk in `CHROMA_PERSIST_DIR`
  (default `backend/data/chroma`, git-ignored). Anonymous telemetry turned off.
  The server needs a persistent disk (EC2 EBS), which is why Lambda is not suitable.
- One collection `paper_chunks`, cosine distance. Each chunk stores metadata
  `{document_id, page}`.
- `add_chunks(document_id, chunks)`: embeds and stores in batches of 64; re-adding a
  document replaces its old chunks.
- `search(document_id, question, top_k)`: embeds the question and returns the
  `top_k` most similar chunks **of that document only** (`where` filter), with
  `score = 1 - cosine distance` (higher = more relevant), sorted descending.
- `delete_document(document_id)`: removes all chunks of a document.

## 6. Answer generation — `app/rag.py`

- LLM: **Google Gemini API** (free tier) through the official `google-genai` SDK,
  temperature 0.2 (factual answers). Note: on the free tier Google may use prompts to
  improve its products, so do not upload confidential papers.
- Model choice (found by real testing on 2026-12-01, see test log):
  - `gemini-2.5-flash` -> 404 "no longer available to new users";
  - `gemini-3.8-flash` (Google's suggestion) -> 503 overloaded, then 504 timeout;
  - `gemini-3.5-flash` -> worked once, then timed out repeatedly (>60 s);
  - **`gemini-3.5-flash-lite` -> ~1 s per answer, good quality. Chosen as `LLM_MODEL`**,
    with `gemini-3.5-flash` as `LLM_FALLBACK_MODEL`.
- Reliability: on HTTP 404/500/503/504 the request is retried once with the fallback
  model. The SDK's own retries (5 attempts with exponential back-off, minutes per
  question) are disabled and each request times out after `LLM_TIMEOUT_SECONDS` (30 s),
  so the worst case is about one minute instead of several.
- `answer_question(store, llm, document_id, question, top_k=4)`:
  0. non-English question -> translated to English for retrieval (see test log);
  1. `store.search()` gets the top-k chunks of this document;
  2. no chunks -> fixed "no relevant text" answer, the LLM is not called;
  3. otherwise the chunks are put in the prompt as `[Excerpt i | page p]` blocks;
  4. the answer is returned **with the retrieved chunks as sources** (page + original
     text). Sources are never written by the LLM, so they are always real paper text.
- System instruction: use ONLY the excerpts, cite pages like `[p. 3]`, say so when the
  excerpts do not contain the answer, no outside knowledge, answer in the question's language.
- Errors are wrapped in `LLMError` with a readable message (missing key, rate limit 429,
  other API errors, empty/blocked response); the API layer will turn them into an HTTP error.
- The LLM sits behind a tiny interface (`generate(system_instruction, prompt)`), so tests
  use a fake LLM and the provider can be swapped without touching the pipeline.

## Test log

Unit tests: `backend/tests/test_pdf_processing.py` (PDFs generated in the test with PyMuPDF).

| date       | input | result |
|------------|-------|--------|
| 2026-12-01 | unit tests (`python -m pytest`) | 22 passed (12 PDF processing + 10 mock API) |
| 2026-12-01 | unit tests after adding vector store | 30 passed (+8 vector store) |
| 2026-12-01 | unit tests after adding RAG answer step (fake LLM, no API call) | 39 passed (+9 RAG) |
| 2026-12-01 | real paper: *The Open Motion Planning Library*, IEEE RAM 2012, 10 pages | 10 pages with text, 71 chunks, chunk length min/avg/max = 280/935/1000 chars, 0.3 s on a laptop CPU; all ligatures normalised |

| 2026-12-01 | unit tests for vector store (real MiniLM model) | 8 passed: relevant chunk ranked first, per-document filter, replace, delete, persistence |
| 2026-12-01 | same real paper, indexing + 4 questions, top 3 chunks each | indexing 71 chunks: 1.5 s; each search ~20 ms (laptop CPU, i5-13500H). Quality judged by checking which pages really contain the answer — see below |

Retrieval quality on the real paper (top 3 per question, judged manually):

| question | top-3 pages | judgement |
|---|---|---|
| Which planning algorithms are implemented in the library? | 1, 7, 3 | good: #1 is the algorithm list (p.1), #2 the "Planning Algorithms" subsection (p.7) |
| How is OMPL integrated with ROS? | 2, 9, 8 | partly: #2 and #3 are the ROS-interface text (pp. 8–9), #1 is off-topic |
| What is OMPL? | 4, 4, 7 | partly: #2 is the conceptual overview (p.4), #1 is off-topic |
| How is OMPL used for teaching? | 4, 2, 7 | poor: teaching is only mentioned on p.1, not retrieved |

Takeaway: relevant text is usually in the top 3 but not always ranked first —
an expected limitation of the small free model. Mitigation: pass the top 4 chunks
to the LLM (default `top_k = 4`) and let it pick the relevant ones. If quality is
not enough for the demo, try a stronger embedding model (trade-off table above).

| 2026-12-01 | unit tests after model fallback + timeouts | 44 passed |
| 2026-12-01 | unit tests after question translation | 47 passed |
| 2026-12-01 | real backend API tests (`test_main_api.py`: real PDF processing + embeddings, fake LLM) | 59 passed in total |
| 2026-12-01 | memory of the real backend process (psutil, sampled every 50 ms; Windows laptop) | 158 MB idle after start; peak 784 MB while processing the 10-page paper (7.9 s); 777 MB while answering. -> deployment needs about 2 GB RAM (see docs/backend-deployment.md) |
| 2026-12-01 | S3 storage tests with moto (simulated S3, us-east-2, fake credentials) | 66 passed in total: save/load, AES256 encryption + content type, missing bucket/object errors, upload through the API lands in S3, S3 failure -> document `failed` |
| 2026-12-01 | real backend started with uvicorn, driven over HTTP like the frontend, same 10-page paper | upload -> `ready` in 8.0 s (71 chunks, includes first model load); English question 1.1 s, Chinese question 1.7 s, both HTTP 200 with correct cited answers and `mock: false` |
| 2026-12-01 | end-to-end with real Gemini API, same paper, 6 questions (final config: flash-lite) | all answered in 0.5–1.2 s; quality judged against the paper text below |

End-to-end answers (real Gemini API, `gemini-3.5-flash-lite`, top 4 chunks), judged by
checking the paper text:

| question | answer (summary) | judgement |
|---|---|---|
| Which planning algorithms are implemented? | PRM, RRT, KPIECE, with pages 1 and 7 | correct and cited; only lists names present in the excerpts |
| How is OMPL integrated with ROS? | ROS interface implementing OMPL base classes, URDF, constraints, attached objects; pp. 2, 8, 9 | correct, detailed, cited |
| What is OMPL? | sampling-based motion planning library, C++, thread-safe, minimal deps; pp. 2, 4 | correct, cited |
| How is OMPL used for teaching? | clarity of concepts for students, OMPL.app GUI for robotics classes; pp. 2, 4, 7 | correct (better than retrieval alone suggested: the LLM used the relevant parts of the 4 chunks) |
| What accuracy on ImageNet? (not in the paper) | "the provided excerpts do not contain this information" | correct refusal, no hallucination |
| OMPL 为什么不包含碰撞检测？(Chinese) | answered in Chinese, but claimed the paper does **not** say OMPL lacks collision checking | **wrong**: p.4 says OMPL "does not include a collision checker". Cause: retrieval failure — the English-only embedding model scores the Chinese question 0.13–0.15 against all chunks; the same question in English retrieves pp. 5 and 4 (score 0.67) |

**Non-English questions (fixed).** all-MiniLM-L6-v2 is an English model, so
non-English questions retrieved wrong chunks (above). Fix in `answer_question`: if the
question contains non-English letters (`needs_translation`), the LLM first translates it
to English; the English text is used **only for retrieval**, and the original question
is sent with the excerpts so the answer is in the user's language. Cost: one extra LLM
call (~1 s) for non-English questions only. Alternative not chosen: a multilingual
embedding model (bigger download and memory, all documents would need re-indexing).

| question (after fix) | searched with | result |
|---|---|---|
| OMPL 为什么不包含碰撞检测？ | Why doesn't OMPL include collision detection? | **correct** now, in Chinese: minimalist design, collision checking left to the user / physics engine [p. 5]; 2.3 s |
| OMPL 支持哪些规划算法？ | What planning algorithms does OMPL support? | partly: retrieved pp. 5, 4, 7 but not the algorithm list on p. 1, so the answer honestly says the names are not all in the excerpts; 1.8 s (retrieval ranking limitation, same as for English) |

Known limitation seen on the real paper: decorative drop caps are extracted as a
separate letter (`R OBOTIC`), and LaTeX accents may appear as separate characters
(`S¸ucan`). Rare, and has little effect on retrieval, so not handled.

Reproduce (from `backend/`):

```bash
python -m app.pdf_processing path/to/paper.pdf
python -m app.vector_store path/to/paper.pdf "What is OMPL?" "How is OMPL integrated with ROS?"
python -m app.rag path/to/paper.pdf "What is OMPL?"      # needs LLM_API_KEY in backend/.env
```
