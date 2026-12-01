"""Milestone 7: library search, project organisation, corrections, dependencies, quality, dossier diffs."""

import pytest
from pydantic import ValidationError

from core.database import session_scope
from core.enums import ProjectStatus
from core.models import AuditLog, Citation, ClaimEvidence, Evidence
from integrations.sources.openalex import normalize_work
from schemas.evidence import ClaimInput, EvidenceInput, LinkInput, SourceClassificationInput, VerificationInput
from schemas.research import ProjectInput, ResearchInput
from services import dossier_service, evidence_service, project_service, research_service, source_service
from services import source_quality_service as sq
from services.citation_audit_service import audit_session
from services.evidence_service import RuleViolation
from services.library_search_service import SearchFilters, search
from tests.fixtures.openalex import work


@pytest.fixture
def world(migrated_db):
    pid = project_service.create_project(ProjectInput(title="Coastal series", project_type="limited_series"))
    a = research_service.create_session(ResearchInput(title="Monsoon ports", project_id=pid,
                                                      research_question="How did monsoons shape trade?"))
    b = research_service.create_session(ResearchInput(title="River markets", research_question="What did markets sell?"))
    s1 = source_service.register_candidate(a, normalize_work(work(1, display_name="Pepper routes of Malabar")), "q").source_id
    s2 = source_service.register_candidate(a, normalize_work(work(2, display_name="Monsoon winds and sail")), "q").source_id
    s3 = source_service.register_candidate(b, normalize_work(work(3, display_name="River salt markets")), "q").source_id
    for sid in (s1, s2, s3):
        evidence_service.classify_source(SourceClassificationInput(source_id=sid, source_type="secondary",
                                                                   access_status="full_text_accessible", note="read"))
    e1 = evidence_service.add_evidence(EvidenceInput(source_id=s1, research_session_id=a, locator_type="page",
                                                     locator_value="12", excerpt="Pepper left Calicut in late August."))
    e2 = evidence_service.add_evidence(EvidenceInput(source_id=s2, research_session_id=a, locator_type="page",
                                                     locator_value="4", excerpt="Ships sailed with the August winds."))
    c1 = evidence_service.create_claim(ClaimInput(research_session_id=a, claim_text="Pepper ships left Calicut in August."))
    c2 = evidence_service.create_claim(ClaimInput(research_session_id=b, claim_text="The river market sold salt weekly."))
    return dict(pid=pid, a=a, b=b, s1=s1, s2=s2, s3=s3, e1=e1, e2=e2, c1=c1, c2=c2)


def link(claim, ev, rel="supports", notes=None):
    return evidence_service.link_evidence(LinkInput(claim_id=claim, evidence_id=ev, relationship=rel, reviewer_notes=notes))


def verify(claim, status, conf="medium", why="Recorded evidence states it."):
    evidence_service.set_verification(VerificationInput(claim_id=claim, status=status, confidence=conf,
                                                        rationale=why if conf != "unassessed" else None))


# --- Search -----------------------------------------------------------------------------

def test_search_across_types_with_and_semantics(world):
    r = search("pepper")
    assert {h.kind for h in r.hits} >= {"source", "evidence", "claim"}
    assert r.counts["source"] == 1 and r.of("source")[0].title == "Pepper routes of Malabar"
    assert search("pepper august").counts["claim"] == 1
    assert search("pepper salt").hits == ()
    ev = search("Calicut").of("evidence")[0]
    assert ev.locator == "page 12" and "Calicut" in ev.snippet and ev.session_title == "Monsoon ports"


def test_search_filters(world):
    assert {h.research_session_id for h in search("", SearchFilters(research_session_id=world["b"])).hits
            if h.research_session_id} == {world["b"]}
    by_project = search("", SearchFilters(project_id=world["pid"], kinds=("claim", "source")))
    assert {h.title for h in by_project.of("claim")} == {"Pepper ships left Calicut in August."}
    assert by_project.counts["source"] == 2
    assert search("", SearchFilters(kinds=("claim",), claim_statuses=("supported",))).hits == ()
    assert search("", SearchFilters(kinds=("source",), access_statuses=("inaccessible",))).hits == ()


def test_search_is_injection_and_wildcard_safe(world):
    assert search("%").hits == ()
    assert search("_").hits == ()
    assert search("' OR 1=1 --").hits == ()


def test_passages_only_returned_for_a_query(world):
    from services import document_service
    from tests.fixtures.documents import make_pdf

    document_service.upload_document(world["a"], world["s1"], "x.pdf", make_pdf(["Cardamom and pepper cargo."]))
    assert search("").counts["passage"] == 0
    assert search("cardamom").of("passage")[0].locator == "page 1"


def test_dossier_search_and_diff(world):
    link(world["c1"], world["e1"])
    v1 = dossier_service.save_dossier(world["a"], "first")
    assert search("Calicut", SearchFilters(kinds=("dossier",))).counts["dossier"] == 1
    assert dossier_service.compare_with_previous(v1.id) == (None, "")
    verify(world["c1"], "supported")
    v2 = dossier_service.save_dossier(world["a"], "verified the claim")
    prev, diff = dossier_service.compare_with_previous(v2.id)
    assert prev == 1
    assert "+- **Pepper ships left Calicut in August.**" in diff
    assert "version 1" in diff and "> Draft · version" not in diff, "volatile header lines are ignored"
    record = dossier_service.get_dossier(v2.id)
    assert record.session_title == "Monsoon ports" and record.change_summary == "verified the claim"


# --- Projects ---------------------------------------------------------------------------

def test_assign_session_and_status(world):
    project_service.assign_session(world["b"], world["pid"])
    detail = project_service.project_detail(world["pid"])
    assert {s.title for s in detail.sessions} == {"Monsoon ports", "River markets"}
    project_service.assign_session(world["b"], None)
    assert len(project_service.project_detail(world["pid"]).sessions) == 1
    project_service.set_project_status(world["pid"], ProjectStatus.ON_HOLD)
    assert project_service.project_detail(world["pid"]).status == "on_hold"
    with session_scope() as s:
        actions = [a.action for a in s.query(AuditLog).order_by(AuditLog.id)]
    assert actions.count("research_session.project_changed") == 2 and "project.status_changed" in actions


# --- Corrections ------------------------------------------------------------------------

def test_unlink_refused_when_it_would_invalidate_status(world):
    lk = link(world["c1"], world["e1"])
    verify(world["c1"], "supported")
    with pytest.raises(RuleViolation, match="Change the claim's status first"):
        evidence_service.unlink_evidence(lk, "wrong page")
    verify(world["c1"], "unsupported", "unassessed")
    evidence_service.unlink_evidence(lk, "wrong page")
    with session_scope() as s:
        assert s.query(ClaimEvidence).count() == 0 and s.query(Citation).count() == 0
        assert s.get(Evidence, world["e1"]) is not None, "evidence is never deleted"
        entry = s.query(AuditLog).filter_by(action="claim.evidence_unlinked").one()
        assert entry.details["reason"] == "wrong page" and entry.details["relationship"] == "supports"


def test_unlink_allowed_when_status_still_valid(world):
    l1, l2 = link(world["c1"], world["e1"]), link(world["c1"], world["e2"])
    verify(world["c1"], "supported")
    evidence_service.unlink_evidence(l2, "duplicate")
    assert evidence_service.get_claim(world["c1"]).verification_status == "supported"
    with pytest.raises(RuleViolation, match="reason"):
        evidence_service.unlink_evidence(l1, "")


def test_editing_reviewed_claim_resets_verification(world):
    link(world["c1"], world["e1"])
    verify(world["c1"], "supported")
    reset = evidence_service.edit_claim_text(world["c1"], "Pepper ships usually left Calicut in late August.", "precision")
    assert reset
    c = evidence_service.get_claim(world["c1"])
    assert (c.verification_status, c.confidence_level, c.confidence_rationale) == ("pending_review", "unassessed", None)
    assert evidence_service.edit_claim_text(world["c2"], "The river market sold salt every week.", "wording") is False
    assert evidence_service.edit_claim_text(world["c2"], "The river market sold salt every week.", "same") is False
    with pytest.raises(RuleViolation):
        evidence_service.edit_claim_text(world["c2"], "short", "x y z")
    with session_scope() as s:
        entry = s.query(AuditLog).filter_by(action="claim.text_edited").first()
        assert entry.details["before"]["text"] == "Pepper ships left Calicut in August."


# --- Dependencies and quality -------------------------------------------------------------

def test_shared_origin_is_not_independent_corroboration(world):
    link(world["c1"], world["e1"]), link(world["c1"], world["e2"])
    verify(world["c1"], "supported")
    codes = {i.code for i in audit_session(world["a"]).issues}
    assert "single_source" not in codes and "shared_origin" not in codes

    sq.add_dependency(sq.DependencyInput(source_id=world["s2"], depends_on_source_id=world["s1"],
                                         dependency_type="repeats", notes="Same press release"))
    shared = [i for i in audit_session(world["a"]).issues if i.code == "shared_origin"]
    assert shared and shared[0].severity == "warning"
    with pytest.raises(RuleViolation):
        sq.add_dependency(sq.DependencyInput(source_id=world["s1"], depends_on_source_id=world["s2"],
                                             dependency_type="derived_from"))
    [dep] = sq.session_dependencies(world["a"])
    assert dep.depends_on_title == "Pepper routes of Malabar"
    sq.remove_dependency(dep.id, "mistaken")
    assert "shared_origin" not in {i.code for i in audit_session(world["a"]).issues}


def test_origin_groups_are_transitive_through_unregistered_sources(world):
    sq.add_dependency(sq.DependencyInput(source_id=world["s1"], depends_on_source_id=world["s3"], dependency_type="derived_from"))
    sq.add_dependency(sq.DependencyInput(source_id=world["s2"], depends_on_source_id=world["s3"], dependency_type="derived_from"))
    assert sq.origin_groups({world["s1"], world["s2"]}) == [{world["s1"], world["s2"]}]


def test_dependency_validation():
    with pytest.raises(ValidationError):
        sq.DependencyInput(source_id=1, depends_on_source_id=1, dependency_type="repeats")


def test_quality_assessment_history_and_limits(world):
    first = sq.assess_quality(sq.QualityInput(source_id=world["s1"], authority=20, methodology=18, relevance=15,
                                              corroboration=10, context=8, rationale="Peer-reviewed; single archive."))
    assert first.total == 71
    sq.assess_quality(sq.QualityInput(source_id=world["s1"], authority=22, methodology=18, relevance=15,
                                      corroboration=16, context=8, rationale="Now corroborated by a second archive."))
    latest = sq.latest_quality([world["s1"], world["s2"]])
    assert latest[world["s1"]].total == 79 and world["s2"] not in latest
    with pytest.raises(ValidationError):
        sq.QualityInput(source_id=1, authority=26, methodology=0, relevance=0, corroboration=0, context=0,
                        rationale="too high authority")
    with pytest.raises(ValidationError):
        sq.QualityInput(source_id=1, authority=1, methodology=1, relevance=1, corroboration=1, context=1, rationale="short")
