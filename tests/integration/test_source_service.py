"""Source registration: provenance, honesty about access, de-duplication, audit."""

from dataclasses import replace

import pytest

from core.database import session_scope
from core.models import AuditLog, SessionSource, Source
from integrations.sources.openalex import normalize_work
from schemas.research import ResearchInput
from services import research_service, source_service
from tests.fixtures.openalex import work


def new_session(title="Ports") -> int:
    return research_service.create_session(
        ResearchInput(title=title, research_question="How did monsoon timing shape trade?"))


@pytest.fixture
def candidate():
    return normalize_work(work(1))


def test_register_creates_source_with_provenance(migrated_db, candidate):
    sid = new_session()
    result = source_service.register_candidate(sid, candidate, "monsoon trade")
    assert result.created_source and result.linked

    with session_scope() as s:
        src = s.get(Source, result.source_id)
        assert src.access_status == "metadata_available", "metadata only — never 'inspected'"
        assert src.source_type == "unclassified", "a researcher classifies the source"
        assert (src.provider, src.external_id, src.doi) == ("openalex", "W1000000001", "10.1234/example.1")
        assert src.author == "A. Author; B. Raw"
        assert src.publisher == "Journal of Examples"
        assert src.access_date is not None
        assert "monsoon trade" in src.provenance_notes
        assert "has not been inspected" in src.provenance_notes
        assert "https://oa.example/1.pdf" in src.provenance_notes

    [view] = source_service.session_sources(sid)
    assert view.discovery_query == "monsoon trade"
    assert source_service.registered_keys(sid) == {("openalex", "W1000000001")}


def test_same_source_twice_is_not_duplicated(migrated_db, candidate):
    sid = new_session()
    source_service.register_candidate(sid, candidate, "q1")
    again = source_service.register_candidate(sid, candidate, "q2")
    assert not again.created_source and not again.linked
    with session_scope() as s:
        assert s.query(Source).count() == 1 and s.query(SessionSource).count() == 1


def test_source_shared_across_sessions(migrated_db, candidate):
    a, b = new_session("Session A"), new_session("Session B")
    first = source_service.register_candidate(a, candidate, "q")
    second = source_service.register_candidate(b, candidate, "q")
    assert second.source_id == first.source_id and second.linked and not second.created_source


def test_dedupe_by_doi_across_providers(migrated_db, candidate):
    sid = new_session()
    first = source_service.register_candidate(sid, candidate, "q")
    other = replace(candidate, provider="crossref", external_id="10.1234/example.1")
    second = source_service.register_candidate(sid, other, "q")
    assert second.source_id == first.source_id and not second.created_source


def test_retraction_is_recorded(migrated_db):
    sid = new_session()
    retracted = normalize_work(work(2, is_retracted=True))
    result = source_service.register_candidate(sid, retracted, "q")
    with session_scope() as s:
        assert "RETRACTED" in s.get(Source, result.source_id).provenance_notes


def test_register_to_missing_session(migrated_db, candidate):
    with pytest.raises(research_service.NotFoundError):
        source_service.register_candidate(999, candidate, "q")


def test_audit_trail(migrated_db, candidate):
    sid = new_session()
    source_service.register_candidate(sid, candidate, "q")
    with session_scope() as s:
        actions = [a.action for a in s.query(AuditLog).order_by(AuditLog.id)]
    assert actions[-2:] == ["source.registered", "source.linked_to_session"]


def test_registry_seeded_with_openalex(migrated_db):
    from services.registry_service import registry_entries
    [entry] = registry_entries()
    assert entry.name == "OpenAlex"
    assert entry.capabilities == ["search"], "only tested capabilities are declared"
    assert "CC0" in entry.terms_notes
