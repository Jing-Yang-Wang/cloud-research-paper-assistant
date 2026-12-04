"""Validation of uploaded PDF files (shared by the mock and the real backend)."""

from fastapi import HTTPException, UploadFile, status

from app import config


async def read_pdf_upload(file: UploadFile) -> tuple[str, bytes]:
    """Return (filename, bytes) or raise the HTTP error defined in docs/api-contract.md."""
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF files are accepted.")

    content = await file.read()
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Uploaded file is empty.")
    if len(content) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File is larger than {config.MAX_UPLOAD_MB} MB.",
        )
    if not content.startswith(b"%PDF"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "File is not a valid PDF.")
    return filename, content
