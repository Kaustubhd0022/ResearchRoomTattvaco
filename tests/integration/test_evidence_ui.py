"""Evidence Centre and dossier UI flows through Streamlit AppTest (no network)."""

import pytest
from streamlit.testing.v1 import AppTest

from config import PROJECT_ROOT
from integrations.sources.openalex import normalize_work
from schemas.research import ResearchInput
from services import dossier_service, evidence_service, research_service, source_service
from tests.fixtures.openalex import work

PAGE = str(PROJECT_ROOT / "app_pages" / "evidence_centre.py")
STUDIO = str(PROJECT_ROOT / "app_pages" / "research_studio.py")


def _by_label(elements, label):
    matches = [e for e in elements if e.label == label]
    assert matches, f"no element labelled {label!r}: {[e.label for e in elements]}"
    return matches[0]


def _md(at) -> str:
    return " ".join(m.value for m in at.markdown)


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


def test_empty_workspace(migrated_db):
    at = AppTest.from_file(PAGE, default_timeout=30)
    at.run()
    assert not at.exception
    assert "No research yet" in _md(at)


def test_record_evidence_create_claim_link_and_verify(research):
    sid, src = research
    at = open_page(PAGE, sid)

    at.text_area(key=f"excerpt_{src}").input("Ships left Calicut in late August each year.")
    at.text_input(key=f"lvalue_{src}").input("42")
    _by_label(at.button, "Record evidence").click().run()
    assert not at.exception, at.exception
    [ev] = evidence_service.session_evidence(sid)
    assert ev.locator_value == "42"

    _by_label(at.text_area, "Claim *").input("Ships left Calicut in late August.")
    _by_label(at.button, "Create claim").click().run()
    [claim] = evidence_service.session_claims(sid)

    # Rule shown to the user: cannot mark supported without evidence.
    at.selectbox(key=f"vs_{claim.id}").set_value("supported")
    _by_label(at.button, "Save verification").click().run()
    assert any("supporting evidence" in e.value for e in at.error)
    assert evidence_service.get_claim(claim.id).verification_status == "unsupported"

    at.selectbox(key=f"le_{claim.id}").set_value(ev.id)
    _by_label(at.button, "Link").click().run()
    assert not at.exception, at.exception
    assert len(evidence_service.get_claim(claim.id).citations) == 1

    at.selectbox(key=f"vs_{claim.id}").set_value("supported")
    at.selectbox(key=f"vc_{claim.id}").set_value("medium")
    at.text_area(key=f"vr_{claim.id}").input("Page 42 states the departure month.")
    _by_label(at.button, "Save verification").click().run()
    assert not at.exception, at.exception
    assert evidence_service.get_claim(claim.id).verification_status == "supported"
    md = _md(at)
    assert "Passed — no critical issues" in md
    assert "still recorded as metadata available" in md, "uninspected source warning surfaced"


def test_contradicting_link_needs_note_in_ui(research):
    sid, src = research
    from schemas.evidence import ClaimInput, EvidenceInput
    e = evidence_service.add_evidence(EvidenceInput(source_id=src, research_session_id=sid,
                                                    excerpt="Ships left in October.", locator_type="page",
                                                    locator_value="9"))
    c = evidence_service.create_claim(ClaimInput(research_session_id=sid, claim_text="Ships left in August."))
    at = open_page(PAGE, sid)
    at.selectbox(key=f"lr_{c}").set_value("contradicts")
    _by_label(at.button, "Link").click().run()
    assert any("point of disagreement" in x.value for x in at.error)
    assert evidence_service.get_claim(c).links == ()


def test_classify_source_requires_reason(research):
    sid, src = research
    at = open_page(PAGE, sid)
    at.selectbox(key=f"access_{src}").set_value("full_text_accessible")
    _by_label(at.button, "Save classification").click().run()
    assert at.error, "reason is required"
    at.text_input(key=f"cnote_{src}").input("Read the open-access PDF")
    _by_label(at.button, "Save classification").click().run()
    assert not at.exception
    [item] = evidence_service.session_source_items(sid)
    assert item.access_status == "full_text_accessible"


def test_ai_extraction_and_import_with_fake_model(research, monkeypatch):
    sid, src = research
    from config import reset_settings_cache
    from integrations.llm import LLMResult, LLMUsage
    from prompts.claim_extraction import CandidateClaim, ClaimExtractionOutput
    from schemas.evidence import EvidenceInput

    excerpt = "Ships reportedly left Calicut in late August."
    e = evidence_service.add_evidence(EvidenceInput(source_id=src, research_session_id=sid, excerpt=excerpt,
                                                    locator_type="page", locator_value="3"))

    class Fake:
        provider = "fake"

        def generate_structured(self, **kw):
            return LLMResult(ClaimExtractionOutput(claims=[
                CandidateClaim(claim_text="Ships reportedly left Calicut in late August.", claim_type="factual",
                               is_opinion=False, relationship="supports",
                               excerpt_basis="reportedly left Calicut in late August", uncertainty_note="reportedly"),
                CandidateClaim(claim_text="Ships carried pepper.", claim_type="factual", is_opinion=False,
                               relationship="supports", excerpt_basis="carried pepper", uncertainty_note=""),
            ]), "fake-model", "r", LLMUsage(1, 2, 3), 4)

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_MODEL", "fake-model")
    reset_settings_cache()
    monkeypatch.setattr("services.llm_service.build_default_client", lambda settings=None: Fake())

    at = open_page(PAGE, sid)
    at.button(key=f"btn_extract_{e}").click().run()
    assert not at.exception, at.exception
    boxes = [cb for cb in at.checkbox if cb.key.startswith(f"pick_{e}_")]
    assert [cb.value for cb in boxes] == [True, False], "unfounded basis is not pre-selected"
    assert "NOT found in the excerpt" in boxes[1].label
    _by_label(at.button, "Import selected claims").click().run()
    assert not at.exception, at.exception
    [claim] = evidence_service.session_claims(sid)
    assert claim.origin == "ai_extracted" and claim.verification_status == "pending_review"


def test_studio_dossier_compile_and_save(research):
    sid, _ = research
    at = open_page(STUDIO, sid)
    _by_label(at.button, "Compile preview").click().run()
    assert not at.exception, at.exception
    assert any("Research Dossier" in m.value for m in at.markdown)
    _by_label(at.button, "Save as new version").click().run()
    assert not at.exception, at.exception
    [d] = dossier_service.session_dossiers(sid)
    assert d.version == 1
