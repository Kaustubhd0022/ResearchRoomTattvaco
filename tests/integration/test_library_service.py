from core.database import session_scope
from core.models import (
    Citation, Claim, ClaimEvidence, DiscoveryItem, Dossier, Evidence, Idea, IdeaClaim,
    Project, ResearchSession, Source,
)
from services import library_service as library


def _seed():
    with session_scope() as s:
        project = Project(title="P", project_type="documentary")
        s.add(project)
        s.flush()
        rs = ResearchSession(project_id=project.id, title="RS", research_question="q?")
        s.add(rs)
        s.flush()
        src = Source(title="Src", source_type="primary", access_status="inaccessible")
        s.add(src)
        s.flush()
        ev_for = Evidence(source_id=src.id, excerpt="for", locator_type="page", locator_value="1")
        ev_against = Evidence(source_id=src.id, excerpt="against")
        ok = Claim(research_session_id=rs.id, claim_text="ok", verification_status="supported",
                   confidence_level="high", confidence_rationale="r")
        conflicted = Claim(research_session_id=rs.id, claim_text="conflicted")
        disputed = Claim(research_session_id=rs.id, claim_text="disputed", verification_status="disputed")
        s.add_all([ev_for, ev_against, ok, conflicted, disputed])
        s.flush()
        s.add_all([
            ClaimEvidence(claim_id=ok.id, evidence_id=ev_for.id, relationship_type="supports"),
            ClaimEvidence(claim_id=conflicted.id, evidence_id=ev_for.id, relationship_type="supports"),
            ClaimEvidence(claim_id=conflicted.id, evidence_id=ev_against.id, relationship_type="contradicts"),
            Citation(claim_id=ok.id, source_id=src.id, citation_text="Src, p.1", locator="p.1"),
        ])
        s.add(Dossier(research_session_id=rs.id, title="D", content_markdown="#"))
        idea = Idea(title="I", format="documentary", score=70)
        s.add(idea)
        s.flush()
        s.add(IdeaClaim(idea_id=idea.id, claim_id=ok.id))
        s.add_all([
            DiscoveryItem(title="A", category="Traditions", status="approved"),
            DiscoveryItem(title="B", category="Professions", status="candidate"),
        ])


def test_empty_lists(migrated_db):
    assert library.list_projects() == []
    assert library.list_claims() == []
    assert library.list_contradictions() == []
    assert library.library_counts().claims == 0


def test_counts_and_relationships(migrated_db):
    _seed()
    counts = library.library_counts()
    assert (counts.claims, counts.evidence, counts.sources, counts.dossiers, counts.ideas) == (3, 2, 1, 1, 1)

    [project] = library.list_projects()
    assert project.session_count == 1 and not project.is_sample
    [session] = library.list_sessions()
    assert session.claim_count == 3
    [source] = library.list_sources()
    assert source.evidence_count == 2 and source.access_status == "inaccessible"
    [dossier] = library.list_dossiers()
    assert dossier.session_title == "RS"
    [idea] = library.list_ideas()
    assert idea.linked_claim_count == 1
    assert library.list_ideas("feature_film") == []


def test_claims_carry_evidence_and_citations(migrated_db):
    _seed()
    claims = {c.claim_text: c for c in library.list_claims()}
    assert claims["ok"].citation_count == 1
    assert [e.relationship_type for e in claims["conflicted"].evidence] == ["supports", "contradicts"]
    assert claims["conflicted"].evidence[0].source_title == "Src"
    assert claims["disputed"].evidence == ()
    assert [c.claim_text for c in library.list_claims(["supported"])] == ["ok"]


def test_contradictions_include_disputed_and_contradicting_evidence(migrated_db):
    _seed()
    assert {c.claim_text for c in library.list_contradictions()} == {"conflicted", "disputed"}


def test_discovery_filters(migrated_db):
    _seed()
    assert library.discovery_categories() == ["Professions", "Traditions"]
    assert [d.title for d in library.list_discoveries(statuses=["approved"])] == ["A"]
    assert [d.title for d in library.list_discoveries(categories=["Professions"])] == ["B"]
    assert len(library.list_discoveries()) == 2
