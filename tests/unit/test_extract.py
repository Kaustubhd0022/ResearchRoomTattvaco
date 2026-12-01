"""PDF/DOCX extraction and chunking."""

import pytest

from integrations.documents.extract import (
    DOCX,
    MAX_CHUNK_CHARS,
    PDF,
    ExtractionError,
    UnsupportedFileError,
    _group,
    _split_long,
    clean_text,
    detect_type,
    extract,
)
from tests.fixtures.documents import (
    PORT_TEXT,
    make_docx,
    make_encrypted_pdf,
    make_image_only_pdf,
    make_pdf,
)


def test_detect_type_by_content_not_name():
    assert detect_type(make_pdf(["x"])) == PDF
    assert detect_type(make_docx([("p", "x")])) == DOCX
    assert detect_type(b"MZ\x90\x00 executable") is None
    assert detect_type(b"PK\x03\x04 not really a zip") is None
    with pytest.raises(UnsupportedFileError):
        extract(b"<html>not a pdf</html>")


def test_pdf_pages_are_preserved_and_chunks_bounded():
    long = "The monsoon shaped trade along the coast. " * 80
    result = extract(make_pdf([PORT_TEXT, long, ""]))
    assert result.kind == PDF and result.page_count == 3
    assert {c.page_number for c in result.chunks} == {1, 2}, "blank page yields no chunk"
    assert all(len(c.text) <= MAX_CHUNK_CHARS for c in result.chunks)
    assert len([c for c in result.chunks if c.page_number == 2]) >= 2
    assert "late August" in result.chunks[0].text


def test_pdf_printed_page_labels():
    labels = [{"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
              {"startpage": 2, "prefix": "", "style": "D", "firstpagenum": 1}]
    result = extract(make_pdf(["front", "preface", "chapter one", "chapter two"], labels))
    by_page = {c.page_number: c.page_label for c in result.chunks}
    assert by_page == {1: "i", 2: "ii", 3: "1", 4: "2"}


def test_pdf_without_labels_has_no_label():
    result = extract(make_pdf(["a page"]))
    assert result.chunks[0].page_label is None


def test_scanned_pdf_fails_honestly():
    with pytest.raises(ExtractionError, match="OCR is not supported"):
        extract(make_image_only_pdf())


def test_encrypted_pdf_rejected():
    with pytest.raises(ExtractionError, match="password"):
        extract(make_encrypted_pdf())


def test_corrupt_pdf_rejected():
    with pytest.raises(ExtractionError, match="damaged"):
        extract(b"%PDF-1.7\n garbage garbage")


def test_docx_sections_and_paragraph_numbers():
    data = make_docx([("p", "Preamble text."), ("h1", "Introduction"), ("p", "First about ports."),
                      ("p", "Second about winds."), ("h1", "Trade"), ("p", "Third about pepper.")])
    result = extract(data)
    assert result.kind == DOCX and result.page_count is None
    refs = [c.section_reference for c in result.chunks]
    assert refs == ["¶ 1", "Introduction · ¶ 3–4", "Trade · ¶ 6"]
    assert result.chunks[1].text == "First about ports.\n\nSecond about winds."


def test_empty_docx_rejected():
    with pytest.raises(ExtractionError):
        extract(make_docx([("p", "   ")]))


def test_clean_text_rejoins_hyphenation_and_spaces():
    assert clean_text("mon-\nsoon  winds\nblew­") == "monsoon winds blew"


def test_split_long_respects_limit_and_sentences():
    text = "Short sentence. " * 200
    parts = _split_long(text, 300)
    assert all(len(p) <= 300 for p in parts)
    assert all(p.endswith(".") for p in parts)
    assert "".join(parts).replace(" ", "") == text.replace(" ", "")
    unbroken = "x" * 1000
    assert all(len(p) <= 300 for p in _split_long(unbroken, 300))


def test_group_tracks_paragraph_ranges():
    chunks = _group(["a" * 100, "b. " * 500, "c" * 50], 1200)
    assert [(f, l) for _, f, l in chunks] == [(0, 0), (1, 1), (1, 2)]
