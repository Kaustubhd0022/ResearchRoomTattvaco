"""Text extraction and chunking for PDF and DOCX (spec Milestone 6).

Pure functions: bytes in, chunks out. No database, no filesystem.

Guarantees
- File type is detected from content, never from the filename.
- Every chunk lies on a single PDF page (or within one DOCX section) and is at
  most ``MAX_CHUNK_CHARS`` characters, so a whole chunk can be recorded as evidence.
- PDF locators prefer the document's printed page label (e.g. "xii", "214") and
  keep the physical page number alongside.
- A PDF without a text layer (e.g. a scan) fails explicitly: OCR is not supported.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

MAX_CHUNK_CHARS = 1200          # below the 1,500-character evidence limit
MAX_PDF_PAGES = 2000
MAX_DOCX_UNCOMPRESSED = 200 * 1024 * 1024  # zip-bomb guard

PDF, DOCX = "pdf", "docx"
MIME = {PDF: "application/pdf",
        DOCX: "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


class ExtractionError(Exception):
    """Extraction failed; the message is safe to show to the user."""


class UnsupportedFileError(ExtractionError):
    pass


@dataclass(frozen=True)
class ChunkData:
    text: str
    page_number: int | None = None
    page_label: str | None = None
    section_reference: str | None = None

    @property
    def word_count(self) -> int:
        return len(self.text.split())


@dataclass(frozen=True)
class ExtractionResult:
    kind: str
    page_count: int | None
    chunks: tuple[ChunkData, ...]


# --- Type detection ------------------------------------------------------------------


def detect_type(data: bytes) -> str | None:
    if data[:5] == b"%PDF-":
        return PDF
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = set(z.namelist())
                if "word/document.xml" in names and "[Content_Types].xml" in names:
                    return DOCX
        except zipfile.BadZipFile:
            return None
    return None


# --- Text helpers ----------------------------------------------------------------------

_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


def clean_text(text: str) -> str:
    text = text.replace("­", "")                       # soft hyphens
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)             # re-join words hyphenated at line ends
    text = text.replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def _split_long(text: str, limit: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split a paragraph longer than ``limit`` at sentence boundaries (hard-wrap as a last resort)."""
    if len(text) <= limit:
        return [text]
    parts, current = [], ""
    for sentence in _SENTENCE_END.split(text):
        while len(sentence) > limit:                         # pathological sentence
            if current:
                parts.append(current)
                current = ""
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > limit // 2 else limit
            parts.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > limit:
            parts.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        parts.append(current)
    return [p for p in parts if p]


def _group(paragraphs: list[str], limit: int = MAX_CHUNK_CHARS) -> list[tuple[str, int, int]]:
    """Group consecutive paragraphs into chunks ≤ limit.

    Returns (text, first_paragraph_index, last_paragraph_index). A paragraph longer
    than the limit is split at sentence boundaries, so one paragraph may span chunks.
    """
    pieces = [(i, piece) for i, para in enumerate(paragraphs) for piece in _split_long(para, limit)]
    chunks: list[tuple[str, int, int]] = []
    buf: list[tuple[int, str]] = []
    for index, piece in pieces:
        if buf and len("\n\n".join([t for _, t in buf] + [piece])) > limit:
            chunks.append(("\n\n".join(t for _, t in buf), buf[0][0], buf[-1][0]))
            buf = []
        buf.append((index, piece))
    if buf:
        chunks.append(("\n\n".join(t for _, t in buf), buf[0][0], buf[-1][0]))
    return chunks


# --- PDF -------------------------------------------------------------------------------


def extract_pdf(data: bytes) -> ExtractionResult:
    import pymupdf

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # malformed file
        raise ExtractionError("The PDF could not be opened; it may be damaged.") from exc
    with doc:
        if doc.needs_pass:
            raise ExtractionError("The PDF is password-protected. Remove the password and upload it again.")
        if doc.page_count > MAX_PDF_PAGES:
            raise ExtractionError(f"The PDF has {doc.page_count} pages; the limit is {MAX_PDF_PAGES}.")
        chunks: list[ChunkData] = []
        for index, page in enumerate(doc, start=1):
            blocks = [b for b in page.get_text("blocks", sort=True) if b[6] == 0]  # text blocks only
            paragraphs = [t for t in (clean_text(b[4]) for b in blocks) if t]
            if not paragraphs:
                continue
            label = (page.get_label() or "").strip()
            label = label if label and label != str(index) else None
            for text, _, _ in _group(paragraphs):
                chunks.append(ChunkData(text=text, page_number=index, page_label=label))
        page_count = doc.page_count
    if not chunks:
        raise ExtractionError(
            "No text layer was found in this PDF; it may be a scanned image. "
            "OCR is not supported yet, so evidence must be typed in from the document."
        )
    return ExtractionResult(PDF, page_count, tuple(chunks))


# --- DOCX ------------------------------------------------------------------------------


def extract_docx(data: bytes) -> ExtractionResult:
    import docx

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_DOCX_UNCOMPRESSED:
                raise ExtractionError("The DOCX file expands to an unreasonable size and was rejected.")
        document = docx.Document(io.BytesIO(data))
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError("The DOCX file could not be opened; it may be damaged.") from exc

    # Paragraph numbers count non-empty body paragraphs (¶ 1 = first), headings included.
    sections: list[tuple[str | None, list[tuple[int, str]]]] = [(None, [])]
    number = 0
    for para in document.paragraphs:
        text = clean_text(para.text)
        if not text:
            continue
        number += 1
        style = (para.style.name if para.style is not None else "") or ""
        if style.lower().startswith(("heading", "title")):
            sections.append((text[:200], []))
        else:
            sections[-1][1].append((number, text))

    chunks: list[ChunkData] = []
    for heading, paras in sections:
        if not paras:
            continue
        numbers = [n for n, _ in paras]
        for text, first, last in _group([t for _, t in paras]):
            span = f"¶ {numbers[first]}" if first == last else f"¶ {numbers[first]}–{numbers[last]}"
            ref = f"{heading} · {span}" if heading else span
            chunks.append(ChunkData(text=text, section_reference=ref[:500]))
    if not chunks:
        raise ExtractionError("No text was found in this DOCX file.")
    return ExtractionResult(DOCX, None, tuple(chunks))


def extract(data: bytes) -> ExtractionResult:
    kind = detect_type(data)
    if kind == PDF:
        return extract_pdf(data)
    if kind == DOCX:
        return extract_docx(data)
    raise UnsupportedFileError("Only PDF and DOCX files are supported (checked by file content, not name).")
