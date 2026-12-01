"""Document upload and evidence-from-passage through the Evidence Centre UI (AppTest)."""

import pytest
from streamlit.testing.v1 import AppTest

from config import PROJECT_ROOT
from integrations.sources.openalex import normalize_work
from schemas.research import ResearchInput
from services import document_service, evidence_service, research_service, source_service
from tests.fixtures.documents import PORT_TEXT, make_image_only_pdf, make_pdf
from tests.fixtures.openalex import work

PAGE = str(PROJECT_ROOT / "app_pages" / "evidence_centre.py")
STUDIO = str(PROJECT_ROOT / "app_pages" / "research_studio.py")


@pytest.fixture
def research(migrated_db):
    sid = research_service.create_session(ResearchInput(title="Ports", research_question="How did monsoons shape trade?"))
    src = source_service.register_candidate(sid, normalize_work(work(1)), "q").source_id
    return sid, src


def open_page(path, sid):
    at = AppTest.from_file(path, default_timeout=30)
    at.query_params["session"] = str(sid)
    at.run()
    assert not at.exception, at.exception
    return at


def _md(at):
    return " ".join(m.value for m in at.markdown)


def test_upload_pdf_via_ui(research):
    sid, src = research
    at = open_page(PAGE, sid)
    at.file_uploader(key=f"upload_{src}").upload("chapter.pdf", make_pdf([PORT_TEXT]), "application/pdf").run()
    at.button(key=f"do_upload_{src}").click().run()
    assert not at.exception, at.exception
    [doc] = document_service.session_documents(sid)
    assert doc.status == "completed" and doc.filename == "chapter.pdf"
    assert "chapter.pdf" in _md(at) and "Text extracted" in _md(at)


def test_failed_extraction_is_shown(research):
    sid, src = research
    at = open_page(PAGE, sid)
    at.file_uploader(key=f"upload_{src}").upload("scan.pdf", make_image_only_pdf(), "application/pdf").run()
    at.button(key=f"do_upload_{src}").click().run()
    assert not at.exception, at.exception
    assert any("OCR" in e.value for e in at.error)


def test_browse_search_and_record_evidence_from_passage(research):
    sid, src = research
    labels = [{"startpage": 0, "prefix": "", "style": "D", "firstpagenum": 214}]
    res = document_service.upload_document(sid, src, "chapter.pdf", make_pdf([PORT_TEXT, "Unrelated page."], labels))
    at = open_page(PAGE, sid)
    md = _md(at)
    assert "Page 214 (PDF page 1)" in md and "Page 215 (PDF page 2)" in md

    at.text_input(key=f"doc_q_{res.document_id}").input("pepper").run()
    assert "<mark>pepper</mark>" in _md(at)
    assert "Page 215" not in _md(at), "search filters passages"

    [chunk] = document_service.document_chunks(res.document_id, "pepper")
    at.text_area(key=f"pe_text_{chunk.id}").input("Ships probably left the port in late August")
    at.button(key=f"FormSubmitter:pe_{chunk.id}-Record evidence from passage").click().run()
    assert not at.exception, at.exception
    [ev] = evidence_service.session_evidence(sid)
    assert ev.locator_value == "214 (PDF page 1)" and ev.document_chunk_id == chunk.id


def test_reworded_excerpt_refused_in_ui(research):
    sid, src = research
    res = document_service.upload_document(sid, src, "chapter.pdf", make_pdf([PORT_TEXT]))
    [chunk] = document_service.document_chunks(res.document_id)
    at = open_page(PAGE, sid)
    at.text_area(key=f"pe_text_{chunk.id}").input("Ships definitely left in August")
    at.button(key=f"FormSubmitter:pe_{chunk.id}-Record evidence from passage").click().run()
    assert any("copied exactly" in e.value for e in at.error)
    assert evidence_service.session_evidence(sid) == []


def test_studio_retrieval_step_reflects_documents(research):
    sid, src = research
    document_service.upload_document(sid, src, "chapter.pdf", make_pdf([PORT_TEXT]))
    at = open_page(STUDIO, sid)
    assert "Upload PDF/DOCX in Evidence Centre" in _md(at)
