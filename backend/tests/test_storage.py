"""Tests for PDF storage. S3 is simulated locally with moto: no AWS account,
no network and no cost. Fake credentials make sure real ones are never used."""

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app import config, storage
from app.documents import DocumentRepository
from app.main import Services, create_app
from app.storage import LocalStorage, S3Storage, StorageError
from app.vector_store import VectorStore
from tests.test_main_api import PAPER, FakeLLM

BUCKET = "test-paper-bucket"
REGION = "us-east-2"


@pytest.fixture
def s3(monkeypatch):
    for name, value in {"AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
                        "AWS_SESSION_TOKEN": "testing", "AWS_DEFAULT_REGION": REGION}.items():
        monkeypatch.setenv(name, value)
    with mock_aws():
        client = boto3.client("s3", region_name=REGION)
        client.create_bucket(Bucket=BUCKET,
                             CreateBucketConfiguration={"LocationConstraint": REGION})
        yield client


def test_s3_save_and_load(s3):
    store = S3Storage(BUCKET, region=REGION, prefix="uploads/")
    key = store.save("doc_abc", b"%PDF-1.4 data")

    assert key == f"s3://{BUCKET}/uploads/doc_abc.pdf"
    obj = s3.get_object(Bucket=BUCKET, Key="uploads/doc_abc.pdf")
    assert obj["Body"].read() == b"%PDF-1.4 data"
    assert obj["ContentType"] == "application/pdf"
    assert obj["ServerSideEncryption"] == "AES256"
    assert store.load(key) == b"%PDF-1.4 data"


def test_s3_missing_bucket_raises_storage_error(s3):
    with pytest.raises(StorageError, match="upload"):
        S3Storage("bucket-that-does-not-exist", region=REGION).save("doc_x", b"%PDF")


def test_s3_missing_object_raises_storage_error(s3):
    with pytest.raises(StorageError, match="read"):
        S3Storage(BUCKET, region=REGION).load(f"s3://{BUCKET}/uploads/missing.pdf")


def test_local_save_and_load(tmp_path):
    store = LocalStorage(str(tmp_path / "uploads"))
    key = store.save("doc_abc", b"%PDF-1.4 data")
    assert store.load(key) == b"%PDF-1.4 data"


def test_get_storage_chooses_s3_only_when_bucket_is_set(s3, monkeypatch, tmp_path):
    monkeypatch.setattr(config, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(config, "S3_BUCKET_NAME", "")
    assert isinstance(storage.get_storage(), LocalStorage)
    monkeypatch.setattr(config, "S3_BUCKET_NAME", BUCKET)
    assert isinstance(storage.get_storage(), S3Storage)


def make_client(tmp_path, file_storage):
    services = Services(
        documents=DocumentRepository(str(tmp_path / "documents.db")),
        store=VectorStore(persist_dir=str(tmp_path / "chroma")),
        storage=file_storage,
        llm=FakeLLM(),
    )
    return TestClient(create_app(lambda: services)), services


def test_upload_through_api_stores_pdf_in_s3(s3, tmp_path):
    client, services = make_client(tmp_path, S3Storage(BUCKET, region=REGION))
    with client:
        doc_id = client.post("/api/documents",
                             files={"file": ("p.pdf", PAPER, "application/pdf")}).json()["document_id"]
        assert client.get(f"/api/documents/{doc_id}").json()["status"] == "ready"
    assert services.documents.get(doc_id).storage_key == f"s3://{BUCKET}/uploads/{doc_id}.pdf"
    assert s3.get_object(Bucket=BUCKET, Key=f"uploads/{doc_id}.pdf")["Body"].read() == PAPER


def test_s3_failure_marks_document_failed(s3, tmp_path):
    client, _ = make_client(tmp_path, S3Storage("bucket-that-does-not-exist", region=REGION))
    with client:
        doc_id = client.post("/api/documents",
                             files={"file": ("p.pdf", PAPER, "application/pdf")}).json()["document_id"]
        status = client.get(f"/api/documents/{doc_id}").json()
    assert status["status"] == "failed"
    assert "storage" in status["error"]
