# Backend (FastAPI)

Owner: Member A (Application & RAG). API contract: [`../docs/api-contract.md`](../docs/api-contract.md).

## Status

| part                        | state                    |
|-----------------------------|--------------------------|
| Mock backend (`app/mock_main.py`) | done — **fake data only** |
| PDF extraction + chunking (`app/pdf_processing.py`) | done, tested |
| Embeddings, vector store, retrieval, LLM answer | not started |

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
  tests/           pytest tests
```
