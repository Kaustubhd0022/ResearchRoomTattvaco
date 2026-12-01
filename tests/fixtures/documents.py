"""Builders for test PDFs and DOCX files (generated in memory; no real documents)."""

import io

import docx
import pymupdf


def make_pdf(pages: list[str], labels: list[dict] | None = None) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_textbox(pymupdf.Rect(72, 72, 520, 770), text, fontsize=10)
    if labels:
        doc.set_page_labels(labels)
    return doc.tobytes()


def make_image_only_pdf() -> bytes:
    """A PDF whose only page content is a drawing — no text layer (like a scan)."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(100, 100, 300, 300), color=(0, 0, 0), fill=(0.5, 0.5, 0.5))
    return doc.tobytes()


def make_encrypted_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "secret")
    return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="pw", owner_pw="owner")


def make_docx(blocks: list[tuple[str, str]]) -> bytes:
    """blocks: (kind, text) where kind is 'h1' or 'p'."""
    d = docx.Document()
    for kind, text in blocks:
        if kind == "h1":
            d.add_heading(text, level=1)
        else:
            d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


PORT_TEXT = ("Ships probably left the port in late August, once the south-west monsoon had eased. "
             "The customs house recorded pepper, cardamom and rice.")
