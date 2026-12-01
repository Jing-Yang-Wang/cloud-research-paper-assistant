# Backend (FastAPI)

Owner: Member A (Application & RAG). API contract: [`../docs/api-contract.md`](../docs/api-contract.md).

## Status

| part                        | state                    |
|-----------------------------|--------------------------|
| Mock backend (`app/mock_main.py`) | done — **fake data only** |
| PDF extraction + chunking (`app/pdf_processing.py`) | done, tested |
| Embeddings + ChromaDB + retrieval (`app/vector_store.py`) | done, tested (free local model) |
| LLM answer with Gemini (`app/rag.py`) | done, tested with the real API (non-English questions translated for retrieval) |
| Real API endpoints, S3 | not started |

Pipeline design and test log: [`../docs/rag-pipeline.md`](../docs/rag-pipeline.md).

## Setup (Python 3.11)

Any isolated environment works. Example with conda:

```bash
conda create -p ./.venv python=3.11
conda activate ./.venv
pip install -r requirements.txt
cp .env.example .env   # then edit; never commit .env
```

## Run the mock backend

From the `backend/` folder:

```bash
uvicorn app.mock_main:app --reload --port 8000
```

Open http://localhost:8000/docs for the Swagger UI.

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
    mock_main.py   MOCK backend for frontend development
    pdf_processing.py  PDF text extraction (per page) and chunking
    vector_store.py    local embeddings + ChromaDB storage + retrieval
    rag.py             prompt + Gemini call -> answer with source references
  data/            (git-ignored) ChromaDB files and the downloaded embedding model
  tests/           pytest tests
```
