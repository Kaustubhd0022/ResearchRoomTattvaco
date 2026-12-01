"""Document upload, storage, extraction records, passage search and evidence-from-passage."""

import os
import stat

import pytest

from config import get_settings
from core.database import session_scope
from core.models import AuditLog, Document, DocumentChunk
from integrations.sources.openalex import normalize_work
from schemas.research import ResearchInput
from services import document_service as docs
from services import evidence_service, research_service, source_service
from services.citation_audit_service import audit_session
from services.evidence_service import RuleViolation
from tests.fixtures.documents import PORT_TEXT, make_docx, make_image_only_pdf, make_pdf
from tests.fixtures.openalex import work


@pytest.fixture
def ctx(migrated_db):
    sid = research_service.create_session(ResearchInput(title="Ports", research_question="How did monsoons shape trade?"))
    src = source_service.register_candidate(sid, normalize_work(work(1)), "q").source_id
    return sid, src


def test_upload_pdf_extracts_and_stores_privately(ctx):
    sid, src = ctx
    labels = [{"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
              {"startpage": 1, "prefix": "", "style": "D", "firstpagenum": 214}]
    result = docs.upload_document(sid, src, "../../etc/passwd.pdf", make_pdf(["Front matter.", PORT_TEXT], labels))

    assert result.status == "completed" and not result.duplicate
    assert result.page_count == 2 and result.chunk_count == 2 and result.error is None
    assert result.source_access_updated
    with session_scope() as s:
        doc = s.get(Document, result.document_id)
        assert doc.filename == "passwd.pdf", "display name only; no path components"
        assert doc.storage_path == f"documents/{doc.content_hash}.pdf", "relative to STORAGE_DIR"
        path = str(docs.stored_file_path(doc.storage_path))
        assert path.startswith(str(get_settings().documents_dir))
        assert len(doc.content_hash) == 64 and doc.size_bytes > 0 and doc.uploaded_in_session_id == sid
    assert os.path.exists(path)
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600

    [item] = docs.session_documents(sid)
    assert (item.kind, item.status, item.chunk_count, item.page_count) == ("PDF", "completed", 2, 2)
    [src_item] = evidence_service.session_source_items(sid)
    assert src_item.access_status == "full_text_accessible"


def test_duplicate_upload_detected_by_content(ctx):
    sid, src = ctx
    data = make_pdf([PORT_TEXT])
    first = docs.upload_document(sid, src, "a.pdf", data)
    second = docs.upload_document(sid, src, "renamed.pdf", data)
    assert second.duplicate and second.document_id == first.document_id
    with session_scope() as s:
        assert s.query(Document).count() == 1


def test_docx_upload(ctx):
    sid, src = ctx
    result = docs.upload_document(sid, src, "notes.docx", make_docx([("h1", "Trade"), ("p", PORT_TEXT)]))
    assert result.status == "completed" and result.page_count is None
    [chunk] = docs.document_chunks(result.document_id)
    assert chunk.section_reference == "Trade · ¶ 2"
    assert chunk.locator == ("paragraph", "Trade · ¶ 2")


def test_rejections(ctx, monkeypatch):
    sid, src = ctx
    with pytest.raises(RuleViolation, match="PDF and DOCX"):
        docs.upload_document(sid, src, "evil.pdf", b"MZ\x90\x00 not a pdf")
    with pytest.raises(RuleViolation, match="empty"):
        docs.upload_document(sid, src, "e.pdf", b"")
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    from config import reset_settings_cache
    reset_settings_cache()
    with pytest.raises(RuleViolation, match="1 MB"):
        docs.upload_document(sid, src, "big.pdf", b"%PDF-" + b"0" * (1024 * 1024 + 1))
    other = research_service.create_session(ResearchInput(title="Other", research_question="Another question?"))
    with pytest.raises(RuleViolation, match="registered"):
        docs.upload_document(other, src, "x.pdf", make_pdf(["x"]))
    with session_scope() as s:
        assert s.query(Document).count() == 0


def test_scanned_pdf_recorded_as_failed_and_source_not_upgraded(ctx):
    sid, src = ctx
    result = docs.upload_document(sid, src, "scan.pdf", make_image_only_pdf())
    assert result.status == "failed" and "OCR" in result.error and result.chunk_count == 0
    assert not result.source_access_updated
    [src_item] = evidence_service.session_source_items(sid)
    assert src_item.access_status == "metadata_available"
    with session_scope() as s:
        actions = [a.action for a in s.query(AuditLog).order_by(AuditLog.id)]
    assert "document.extraction_failed" in actions


def test_passage_search_is_safe_and_multi_term(ctx):
    sid, src = ctx
    result = docs.upload_document(sid, src, "a.pdf", make_pdf([PORT_TEXT, "Nothing relevant here at all."]))
    assert [c.page_number for c in docs.document_chunks(result.document_id, "pepper")] == [1]
    assert [c.page_number for c in docs.document_chunks(result.document_id, "PEPPER rice")] == [1]
    assert docs.document_chunks(result.document_id, "pepper relevant") == []
    assert docs.document_chunks(result.document_id, "%") == [], "wildcards are escaped"
    assert len(docs.document_chunks(result.document_id)) == 2


def test_evidence_from_passage_fills_locator_and_requires_verbatim(ctx):
    sid, src = ctx
    labels = [{"startpage": 0, "prefix": "", "style": "D", "firstpagenum": 214}]
    result = docs.upload_document(sid, src, "a.pdf", make_pdf([PORT_TEXT], labels))
    [chunk] = docs.document_chunks(result.document_id)
    assert chunk.locator == ("page", "214 (PDF page 1)")

    with pytest.raises(RuleViolation, match="exactly"):
        docs.evidence_from_chunk(sid, chunk.id, "Ships certainly left the port in late August")
    ev_id = docs.evidence_from_chunk(sid, chunk.id, "Ships probably left the port in late August")
    [ev] = evidence_service.session_evidence(sid)
    assert ev.id == ev_id and ev.document_chunk_id == chunk.id
    assert (ev.locator_type, ev.locator_value) == ("page", "214 (PDF page 1)")
    assert docs.evidence_count_for_document(result.document_id) == 1


def test_evidence_from_document_passes_inspection_check(ctx):
    """Evidence taken from an uploaded document no longer triggers 'source not inspected'."""
    from schemas.evidence import ClaimInput, LinkInput

    sid, src = ctx
    result = docs.upload_document(sid, src, "a.pdf", make_pdf([PORT_TEXT]))
    [chunk] = docs.document_chunks(result.document_id)
    ev = docs.evidence_from_chunk(sid, chunk.id, "Ships probably left the port in late August")
    c = evidence_service.create_claim(ClaimInput(research_session_id=sid, claim_text="Ships probably left in late August."))
    evidence_service.link_evidence(LinkInput(claim_id=c, evidence_id=ev, relationship="supports"))
    codes = {i.code for i in audit_session(sid).issues}
    assert "source_not_inspected" not in codes


def test_chunks_cascade_with_document(ctx):
    sid, src = ctx
    result = docs.upload_document(sid, src, "a.pdf", make_pdf([PORT_TEXT]))
    with session_scope() as s:
        assert s.query(DocumentChunk).count() == 1
        s.delete(s.get(Document, result.document_id))
    with session_scope() as s:
        assert s.query(DocumentChunk).count() == 0


def test_delete_document_keeps_evidence_and_removes_file(ctx):
    sid, src = ctx
    result = docs.upload_document(sid, src, "a.pdf", make_pdf([PORT_TEXT]))
    [chunk] = docs.document_chunks(result.document_id)
    ev_id = docs.evidence_from_chunk(sid, chunk.id, "Ships probably left the port in late August")
    with session_scope() as s:
        path = docs.stored_file_path(s.get(Document, result.document_id).storage_path)
    assert path.exists()
    with pytest.raises(RuleViolation, match="reason"):
        docs.delete_document(result.document_id, "")
    details = docs.delete_document(result.document_id, "wrong edition")
    assert details["evidence_kept"] == 1 and details["file_removed"]
    assert not path.exists()
    [ev] = evidence_service.session_evidence(sid)
    assert ev.id == ev_id and ev.document_chunk_id is None
    assert ev.locator_value == "1" and "late August" in ev.excerpt, "evidence keeps excerpt and locator"
    assert docs.session_documents(sid) == []
    with session_scope() as s:
        assert s.query(DocumentChunk).count() == 0
        assert s.query(AuditLog).filter_by(action="document.deleted").one().details["reason"] == "wrong edition"


def test_shared_file_kept_until_last_reference(ctx):
    sid, src = ctx
    src2 = source_service.register_candidate(sid, normalize_work(work(2)), "q").source_id
    data = make_pdf([PORT_TEXT])
    a = docs.upload_document(sid, src, "a.pdf", data)
    b = docs.upload_document(sid, src2, "b.pdf", data)
    assert docs.delete_document(a.document_id, "duplicate")["file_removed"] is False
    with session_scope() as s:
        path = docs.stored_file_path(s.get(Document, b.document_id).storage_path)
    assert path.exists()
    assert docs.delete_document(b.document_id, "done")["file_removed"] is True
    assert not path.exists()


def test_delete_requires_editor(ctx):
    from core.access import Actor, PermissionDeniedError, acting_as

    sid, src = ctx
    result = docs.upload_document(sid, src, "a.pdf", make_pdf([PORT_TEXT]))
    with acting_as(Actor(None, "r@x.test", "r", "researcher")):
        with pytest.raises(PermissionDeniedError):
            docs.delete_document(result.document_id, "nope")


def test_legacy_absolute_path_resolves_after_move(ctx):
    assert docs.stored_file_path("/old/server/storage/documents/abc.pdf") == get_settings().documents_dir / "abc.pdf"
