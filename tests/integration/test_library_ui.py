"""Milestone 7 UI flows (AppTest)."""

import pytest
from streamlit.testing.v1 import AppTest

from config import PROJECT_ROOT
from integrations.sources.openalex import normalize_work
from schemas.evidence import ClaimInput, EvidenceInput, LinkInput, SourceClassificationInput, VerificationInput
from schemas.research import ProjectInput, ResearchInput
from services import dossier_service, evidence_service, project_service, research_service, source_service
from services import source_quality_service as sq
from tests.fixtures.openalex import work

PAGES = PROJECT_ROOT / "app_pages"


def run(page, sid=None):
    at = AppTest.from_file(str(PAGES / page), default_timeout=30)
    if sid:
        at.query_params["session"] = str(sid)
    at.run()
    assert not at.exception, at.exception
    return at


def md(at):
    return " ".join(m.value for m in at.markdown)


@pytest.fixture
def w(migrated_db):
    pid = project_service.create_project(ProjectInput(title="Coastal series"))
    sid = research_service.create_session(ResearchInput(title="Monsoon ports", project_id=pid,
                                                        research_question="How did monsoons shape trade?"))
    s1 = source_service.register_candidate(sid, normalize_work(work(1, display_name="Pepper routes")), "q").source_id
    s2 = source_service.register_candidate(sid, normalize_work(work(2, display_name="Monsoon winds")), "q").source_id
    for x in (s1, s2):
        evidence_service.classify_source(SourceClassificationInput(source_id=x, source_type="secondary",
                                                                   access_status="full_text_accessible", note="read"))
    e1 = evidence_service.add_evidence(EvidenceInput(source_id=s1, research_session_id=sid, locator_type="page",
                                                     locator_value="12", excerpt="Pepper left Calicut in late August."))
    e2 = evidence_service.add_evidence(EvidenceInput(source_id=s2, research_session_id=sid, locator_type="page",
                                                     locator_value="4", excerpt="Ships sailed with the August winds."))
    c = evidence_service.create_claim(ClaimInput(research_session_id=sid, claim_text="Pepper ships left Calicut in August."))
    l1 = evidence_service.link_evidence(LinkInput(claim_id=c, evidence_id=e1, relationship="supports"))
    l2 = evidence_service.link_evidence(LinkInput(claim_id=c, evidence_id=e2, relationship="supports"))
    evidence_service.set_verification(VerificationInput(claim_id=c, status="supported", confidence="medium",
                                                        rationale="Two sources state it."))
    return dict(pid=pid, sid=sid, s1=s1, s2=s2, c=c, l1=l1, l2=l2)


def test_library_search_highlights_and_filters(w):
    at = run("knowledge_library.py")
    at.text_input(key="lib_q").input("Calicut").run()
    assert not at.exception, at.exception
    text = md(at)
    heads = [h.value for h in at.subheader]
    assert "<mark>Calicut</mark>" in text and "Research: Monsoon ports" in text
    assert "Evidence (1)" in heads and "Claims (1)" in heads
    at.multiselect(key="lib_kinds").set_value(["claim"]).run()
    heads = [h.value for h in at.subheader]
    assert "Evidence (1)" not in heads and "Claims (1)" in heads


def test_library_dossier_viewer_and_diff(w):
    dossier_service.save_dossier(w["sid"], "first")
    evidence_service.edit_claim_text(w["c"], "Pepper ships left Calicut in late August.", "precision")
    dossier_service.save_dossier(w["sid"], "after edit")
    at = run("knowledge_library.py")
    assert any("late August" in c.value for c in at.code), "diff shows the reworded claim"
    assert "Change note: after edit" in md(at)


def test_projects_organise(w):
    other = research_service.create_session(ResearchInput(title="River markets", research_question="What did markets sell?"))
    at = run("projects.py")
    at.selectbox(key=f"proj_add_{w['pid']}").set_value(other)
    at.button(key=f"proj_add_btn_{w['pid']}").click().run()
    assert not at.exception
    assert {s.id for s in project_service.project_detail(w["pid"]).sessions} == {w["sid"], other}
    at.button(key=f"proj_rm_{w['pid']}_{other}").click().run()
    assert {s.id for s in project_service.project_detail(w["pid"]).sessions} == {w["sid"]}


def test_unlink_and_edit_in_evidence_centre(w):
    at = run("evidence_centre.py", w["sid"])
    at.text_input(key=f"ur_{w['l2']}").input("duplicate support")
    at.button(key=f"FormSubmitter:unlink_{w['l2']}-Unlink evidence").click().run()
    assert not at.exception, at.exception
    assert len(evidence_service.get_claim(w["c"]).links) == 1

    at.text_input(key=f"ur_{w['l1']}").input("wrong page")
    at.button(key=f"FormSubmitter:unlink_{w['l1']}-Unlink evidence").click().run()
    assert any("Change the claim's status first" in e.value for e in at.error)

    at.text_area(key=f"et_{w['c']}").input("Pepper ships usually left Calicut in late August.")
    at.text_input(key=f"er_{w['c']}").input("more precise")
    at.button(key=f"FormSubmitter:edit_{w['c']}-Save wording").click().run()
    assert evidence_service.get_claim(w["c"]).verification_status == "pending_review"


def test_quality_and_shared_origin_in_evidence_centre(w):
    at = run("evidence_centre.py", w["sid"])
    at.text_area(key=f"q_rat_{w['s1']}").input("Peer-reviewed journal; single archive.")
    at.button(key=f"FormSubmitter:quality_{w['s1']}-Save assessment").click().run()
    assert not at.exception, at.exception
    assert sq.latest_quality([w["s1"]])[w["s1"]].total == 12 + 12 + 10 + 10 + 5

    at.selectbox(key=f"dep_on_{w['s2']}").set_value(w["s1"])
    at.selectbox(key=f"dep_type_{w['s2']}").set_value("repeats")
    at.button(key=f"FormSubmitter:dep_{w['s2']}-Record shared origin").click().run()
    assert not at.exception, at.exception
    assert "share one origin" in md(at), "audit now warns that support is not independent"
    assert "Quality 49/100" in md(at)
