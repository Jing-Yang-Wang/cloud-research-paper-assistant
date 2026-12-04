# Backend (FastAPI)

Owner: Member A (Application & RAG). API contract: [`../docs/api-contract.md`](../docs/api-contract.md).

## Status

| part                        | state                    |
|-----------------------------|--------------------------|
| Mock backend (`app/mock_main.py`) | done — **fake data only** |
| PDF extraction + chunking (`app/pdf_processing.py`) | done, tested |
| Embeddings + ChromaDB + retrieval (`app/vector_store.py`) | done, tested (free local model) |
| LLM answer with Gemini (`app/rag.py`) | done, tested with the real API (non-English questions translated for retrieval) |
| Real backend API (`app/main.py`) | done, tested end-to-end with a real paper and Gemini |
| S3 storage for uploaded PDFs (`app/storage.py`) | done, tested with simulated S3 (moto); real bucket test pending (bucket from Terraform) |

Pipeline design and test log: [`../docs/rag-pipeline.md`](../docs/rag-pipeline.md).

## Setup (Python 3.11)

Any isolated environment works. Example with conda:

```bash
conda create -p ./.venv python=3.11
conda activate ./.venv
pip install -r requirements.txt
cp .env.example .env   # then edit; never commit .env
```

## Run

From the `backend/` folder:

```bash
uvicorn app.main:app --port 8000            # REAL backend (needs LLM_API_KEY in .env for /api/ask)
uvicorn app.mock_main:app --reload --port 8000   # MOCK backend (fake data, no key needed)
```

Open http://localhost:8000/docs for the Swagger UI. The real backend keeps its data in
`backend/data/` (SQLite document records, ChromaDB, uploaded PDFs, embedding model).
The first upload after start-up is slower because the embedding model is loaded.

## Tests

```bash
python -m pytest
```

## Layout

```
backend/
  app/
    config.py      settings from environment / .env
    schemas.py     request/response models = API contract (shared by mock and real backend)
    main.py        REAL backend: API endpoints + background PDF processing
    mock_main.py   MOCK backend for frontend development
    uploads.py     upload validation (shared by both backends)
    documents.py   document records (status, counts, errors) in SQLite
    storage.py     storage of the original PDFs: S3 if S3_BUCKET_NAME is set, else local folder
    pdf_processing.py  PDF text extraction (per page) and chunking
    vector_store.py    local embeddings + ChromaDB storage + retrieval
    rag.py             prompt + Gemini call -> answer with source references
  data/            (git-ignored) ChromaDB files and the downloaded embedding model
  tests/           pytest tests
```
