"""Storage of the original uploaded PDF files.

- S3Storage: Amazon S3 (used on AWS). Selected when S3_BUCKET_NAME is set.
- LocalStorage: a folder on the server disk (local development, no AWS needed).

Both have the same two methods, so the rest of the backend does not care which
one is used (see get_storage).
"""

from pathlib import Path
from typing import Protocol

from app import config


class StorageError(Exception):
    """The PDF could not be stored or read (e.g. missing bucket or permissions)."""


class Storage(Protocol):
    def save(self, document_id: str, data: bytes) -> str:
        """Store the PDF and return its storage key / location."""

    def load(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, directory: str):
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)

    def save(self, document_id: str, data: bytes) -> str:
        path = self._dir / f"{document_id}.pdf"
        path.write_bytes(data)
        return str(path)

    def load(self, key: str) -> bytes:
        return Path(key).read_bytes()


class S3Storage:
    """Stores PDFs as s3://<bucket>/<prefix><document_id>.pdf.

    AWS credentials are NOT configured here: boto3 finds them itself. On EC2 this
    is the instance's IAM role (no keys on the server); locally it would be the
    AWS CLI profile or environment variables.
    """

    def __init__(self, bucket: str, region: str = config.AWS_REGION,
                 prefix: str = config.S3_PREFIX, client=None):
        import boto3  # imported here so local development without S3 needs no AWS setup

        self._bucket = bucket
        self._prefix = prefix
        self._s3 = client or boto3.client("s3", region_name=region)

    def save(self, document_id: str, data: bytes) -> str:
        from botocore.exceptions import BotoCoreError, ClientError

        key = f"{self._prefix}{document_id}.pdf"
        try:
            self._s3.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType="application/pdf",
                ServerSideEncryption="AES256",  # encrypted at rest
            )
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"Could not upload PDF to S3: {exc}") from exc
        return f"s3://{self._bucket}/{key}"

    def load(self, key: str) -> bytes:
        from botocore.exceptions import BotoCoreError, ClientError

        bucket, _, object_key = key.removeprefix("s3://").partition("/")
        try:
            return self._s3.get_object(Bucket=bucket, Key=object_key)["Body"].read()
        except (BotoCoreError, ClientError) as exc:
            raise StorageError(f"Could not read PDF from S3: {exc}") from exc


def get_storage() -> Storage:
    if config.S3_BUCKET_NAME:
        return S3Storage(config.S3_BUCKET_NAME)
    return LocalStorage(config.UPLOAD_DIR)
