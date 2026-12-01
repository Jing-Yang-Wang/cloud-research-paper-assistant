# Backend Deployment Notes (for Member B)

What the FastAPI backend needs on AWS. Member B owns the infrastructure and
Terraform; this file lists the requirements from the application side.

## What runs

- One process: `uvicorn app.main:app --host 0.0.0.0 --port 8000`, started from `backend/`.
- Python 3.11 on Linux x86_64. Install: `pip install -r backend/requirements.txt`
  (about 700 MB of packages).
- **Run exactly one instance with one worker.** ChromaDB and the SQLite document
  records are files on the local disk, so several instances or `--workers > 1`
  would each see different data. One instance is plenty for this project.

## Server

| item | requirement | why |
|---|---|---|
| compute | EC2 (e.g. a free-tier micro/small instance) or ECS with a persistent volume — **not Lambda** | data lives on local disk; PDFs are processed in a background task after the HTTP response |
| memory | **2 GB recommended** (e.g. t3.small). A 1 GB instance (t3.micro) is risky: add a 2 GB swap file | measured peak 784 MB for the backend process while processing a 10-page paper (158 MB idle after start); the OS needs memory too |
| disk | persistent (EBS); about 1 GB for packages, plus `backend/data/` (≈170 MB embedding model + vectors + SQLite) | data must survive restarts |
| outbound internet | yes | Gemini API (`generativelanguage.googleapis.com`), S3, and a one-time ≈80 MB model download on first start |
| inbound | port 8000 (or behind a reverse proxy / load balancer) | |

## Environment variables

| variable | value on AWS | notes |
|---|---|---|
| `LLM_API_KEY` | Gemini API key | **secret**: store in SSM Parameter Store (SecureString) or Secrets Manager, never in Terraform code or git |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | default, can be omitted |
| `LLM_FALLBACK_MODEL` | `gemini-3.5-flash` | default, can be omitted |
| `S3_BUCKET_NAME` | bucket created by Terraform | if empty, PDFs are stored on local disk instead |
| `AWS_REGION` | `us-east-2` | |
| `CORS_ORIGINS` | the frontend URL, e.g. `https://app.example.com` | comma-separated; without it the browser blocks the frontend's requests |
| `CHROMA_PERSIST_DIR`, `DOCUMENTS_DB_PATH`, `EMBEDDING_MODEL_DIR`, `UPLOAD_DIR` | optional | default to folders under `backend/data/` |

No AWS access keys are needed in the environment: boto3 uses the instance's IAM role.

## S3 bucket and IAM

- Bucket in `us-east-2`, Block Public Access on (the PDFs are never served publicly).
- Objects are written as `uploads/<document_id>.pdf` with server-side encryption (AES256).
- The instance role needs only:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::<bucket-name>/uploads/*"
    }
  ]
}
```

## Health check and timeouts

- Health check: `GET /api/health` -> `200 {"status": "ok", "mock": false, ...}`.
- `POST /api/ask` usually answers in 1–2 s but can take up to about 1 minute when the
  free Gemini models are busy. **Set proxy / load balancer idle timeouts to at least
  90 s** (an AWS ALB defaults to 60 s).
- Uploads are up to 20 MB (`MAX_UPLOAD_MB`). If nginx is used: `client_max_body_size 25m;`.

## Smoke test after deployment

```bash
curl https://<backend>/api/health
curl -F "file=@paper.pdf;type=application/pdf" https://<backend>/api/documents
curl https://<backend>/api/documents/<document_id>          # wait for "ready"
curl -H "Content-Type: application/json" \
     -d '{"document_id":"<document_id>","question":"What is the main contribution?"}' \
     https://<backend>/api/ask
```

Then check that `s3://<bucket>/uploads/<document_id>.pdf` exists.
