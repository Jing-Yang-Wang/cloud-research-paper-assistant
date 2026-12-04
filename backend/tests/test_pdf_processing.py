"""Tests for PDF extraction and chunking, using PDFs generated on the fly with PyMuPDF."""

import pymupdf
import pytest

from app.pdf_processing import (
    PageText,
    PDFProcessingError,
    chunk_pages,
    clean_text,
    extract_pages,
    split_text,
)


def make_pdf(page_texts: list[str]) -> bytes:
    """Create a PDF with one page per string (empty string = blank page)."""
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        if text:
            page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


SENTENCE = "Retrieval augmented generation grounds answers in source documents. "


def test_extract_pages_keeps_page_numbers_and_skips_blank_pages():
    pdf = make_pdf(["Introduction to the method.", "", "Experiments and results."])
    pages = extract_pages(pdf)
    assert [p.page for p in pages] == [1, 3]
    assert pages[0].text == "Introduction to the method."
    assert pages[1].text == "Experiments and results."


def test_extract_rejects_invalid_pdf():
    with pytest.raises(PDFProcessingError):
        extract_pages(b"this is not a pdf")


def test_extract_rejects_pdf_without_text():
    with pytest.raises(PDFProcessingError, match="No extractable text"):
        extract_pages(make_pdf(["", ""]))


def test_extract_rejects_encrypted_pdf():
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "secret text")
    data = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="pw")
    doc.close()
    with pytest.raises(PDFProcessingError, match="password"):
        extract_pages(data)


def test_clean_text_joins_hyphenated_words_and_whitespace():
    assert clean_text("embed-\nding  vectors\nare   useful\n") == "embedding vectors are useful"


def test_clean_text_expands_ligatures():
    assert clean_text("a signiﬁcant eﬀect") == "a significant effect"


def test_split_text_short_text_is_one_piece():
    assert split_text("just a few words", chunk_size=100, overlap=10) == ["just a few words"]


def test_split_text_respects_size_overlap_and_keeps_all_words():
    text = SENTENCE * 40  # ~2700 characters
    pieces = split_text(text, chunk_size=300, overlap=60)

    assert len(pieces) > 1
    assert all(len(p) <= 300 for p in pieces)
    # consecutive pieces overlap: the next piece starts with words from the end of the previous
    for prev, nxt in zip(pieces, pieces[1:]):
        first_words = " ".join(nxt.split()[:3])
        assert first_words in prev
    # no word is lost: first piece starts the text, last piece ends it
    assert text.strip().startswith(pieces[0])
    assert text.strip().endswith(pieces[-1])


def test_split_text_word_longer_than_chunk_size_is_kept():
    long_word = "x" * 50
    assert split_text(f"a {long_word} b", chunk_size=20, overlap=5) == ["a", long_word, "b"]


def test_split_text_invalid_overlap():
    with pytest.raises(ValueError):
        split_text("text", chunk_size=100, overlap=100)


def test_chunk_pages_ids_pages_and_original_text():
    pages = [PageText(page=2, text=SENTENCE * 20), PageText(page=5, text="Short conclusion.")]
    chunks = chunk_pages(pages, document_id="doc_test", chunk_size=300, overlap=50)

    assert len({c.chunk_id for c in chunks}) == len(chunks)  # ids unique
    assert chunks[0].chunk_id == "doc_test_p2_c0"
    assert chunks[-1].chunk_id == f"doc_test_p5_c{len(chunks) - 1}"
    assert chunks[-1].text == "Short conclusion."
    for c in chunks:
        page_text = next(p.text for p in pages if p.page == c.page)
        assert c.text in page_text  # chunk text is copied from its own page, unchanged


def test_full_pipeline_on_generated_pdf():
    pdf = make_pdf([SENTENCE * 15, SENTENCE * 15])
    chunks = chunk_pages(extract_pages(pdf), document_id="doc_x", chunk_size=400, overlap=80)
    assert {c.page for c in chunks} == {1, 2}
    assert all("Retrieval" in c.text or "documents" in c.text for c in chunks)
