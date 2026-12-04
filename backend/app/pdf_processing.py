"""PDF text extraction and chunking (first two steps of the RAG pipeline).

    PDF bytes --extract_pages()--> [PageText(page, text)] --chunk_pages()--> [Chunk]

Design choices (see docs/rag-pipeline.md):
- Chunks never cross a page boundary, so every chunk has exactly one page
  number and the source reference shown to the user is always correct.
- Chunks are cut at word boundaries, about `chunk_size` characters long,
  and consecutive chunks of the same page share about `overlap` characters,
  so a sentence cut at a boundary still appears whole in one of the chunks.
- Chunk text is the cleaned original text: never rewritten or summarised.
"""

import re
import sys
import unicodedata
from dataclasses import dataclass

import pymupdf

DEFAULT_CHUNK_SIZE = 1000  # characters
DEFAULT_OVERLAP = 200      # characters
MIN_PAGE_CHARS = 20        # pages with less text (e.g. a lone page number) are skipped


class PDFProcessingError(Exception):
    """The PDF cannot be used (invalid, encrypted, or contains no extractable text)."""


@dataclass
class PageText:
    page: int  # 1-based page number
    text: str


@dataclass
class Chunk:
    chunk_id: str
    page: int
    text: str


def clean_text(text: str) -> str:
    """Normalise text extracted from a PDF page."""
    text = unicodedata.normalize("NFKC", text)     # ligatures like "ﬁ" -> "fi" (common in LaTeX PDFs)
    text = text.replace("­", "")              # soft hyphens
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)   # re-join words hyphenated at line end
    text = re.sub(r"\s+", " ", text)               # line breaks / repeated spaces -> one space
    return text.strip()


def extract_pages(pdf_bytes: bytes) -> list[PageText]:
    """Extract cleaned text of every page. Pages without real text are skipped."""
    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several error types for broken files
        raise PDFProcessingError(f"Cannot open PDF: {exc}") from exc

    with doc:
        if doc.needs_pass:
            raise PDFProcessingError("PDF is password protected.")
        pages = []
        for number, page in enumerate(doc, start=1):
            text = clean_text(page.get_text("text"))
            if len(text) >= MIN_PAGE_CHARS:
                pages.append(PageText(page=number, text=text))

    if not pages:
        raise PDFProcessingError(
            "No extractable text found (the PDF may be scanned images; OCR is not supported)."
        )
    return pages


def split_text(text: str, chunk_size: int = DEFAULT_CHUNK_SIZE,
               overlap: int = DEFAULT_OVERLAP) -> list[str]:
    """Split text into word-aligned pieces of at most ~chunk_size characters with overlap."""
    if not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be >= 0 and smaller than chunk_size")

    words = text.split()
    pieces: list[str] = []
    start = 0
    while start < len(words):
        # take words until the piece would exceed chunk_size (always at least one word)
        end, length = start, 0
        while end < len(words) and (end == start or length + 1 + len(words[end]) <= chunk_size):
            length += len(words[end]) + (1 if end > start else 0)
            end += 1
        pieces.append(" ".join(words[start:end]))
        if end == len(words):
            break

        # step back so the next piece starts with ~overlap characters of this one
        next_start, back = end, 0
        while next_start - 1 > start and back + len(words[next_start - 1]) + 1 <= overlap:
            next_start -= 1
            back += len(words[next_start]) + 1
        start = next_start
    return pieces


def chunk_pages(pages: list[PageText], document_id: str,
                chunk_size: int = DEFAULT_CHUNK_SIZE,
                overlap: int = DEFAULT_OVERLAP) -> list[Chunk]:
    """Split every page into chunks. chunk_id = <document_id>_p<page>_c<index in document>."""
    chunks: list[Chunk] = []
    for page in pages:
        for piece in split_text(page.text, chunk_size, overlap):
            chunks.append(Chunk(
                chunk_id=f"{document_id}_p{page.page}_c{len(chunks)}",
                page=page.page,
                text=piece,
            ))
    return chunks


if __name__ == "__main__":
    # Manual check on a real paper:  python -m app.pdf_processing path/to/paper.pdf
    with open(sys.argv[1], "rb") as f:
        extracted = extract_pages(f.read())
    result = chunk_pages(extracted, document_id="doc_local")
    sizes = [len(c.text) for c in result]
    print(f"pages with text: {len(extracted)}")
    print(f"chunks: {len(result)}  (chars min/avg/max: "
          f"{min(sizes)}/{sum(sizes) // len(sizes)}/{max(sizes)})")
    for c in result[:2]:
        print(f"\n[{c.chunk_id}] page {c.page}\n{c.text[:300]}...")
