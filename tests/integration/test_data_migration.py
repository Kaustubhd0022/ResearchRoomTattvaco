"""ops.data_migration: copy, validate, refuse unsafe targets. PostgreSQL variant runs with RR_TEST_POSTGRES_URL."""

import os

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from core.database import reset_engine_cache, session_scope
from core.models import Claim, ClaimEvidence, User
from integrations.sources.openalex import normalize_work
from ops.data_migration import MigrationAbort, migrate
from schemas.evidence import ClaimInput, EvidenceInput, LinkInput, SourceClassificationInput, VerificationInput
from schemas.research import ResearchInput
from services import evidence_service, research_service, source_service
from tests.conftest import alembic_config
from tests.fixtures.openalex import work


@pytest.fixture
def populated_sqlite(tmp_path, monkeypatch):
    """A realistic SQLite source built through the services."""
    url = f"sqlite:///{tmp_path / 'source.db'}"
    command.upgrade(alembic_config(url), "head")
    monkeypatch.setenv("DATABASE_URL", url)
    from config import reset_settings_cache
    reset_settings_cache()
    reset_engine_cache()
    sid = research_service.create_session(ResearchInput(title="Ports", research_question="How did winds shape trade?",
                                                        subject_categories=["History", "Economy"]))
    src = source_service.register_candidate(sid, normalize_work(work(1)), "monsoon").source_id
    evidence_service.classify_source(SourceClassificationInput(source_id=src, source_type="primary",
                                                               access_status="full_text_accessible", note="read"))
    ev = evidence_service.add_evidence(EvidenceInput(source_id=src, research_session_id=sid, locator_type="page",
                                                     locator_value="12", excerpt="Ships left in late August."))
    c = evidence_service.create_claim(ClaimInput(research_session_id=sid, claim_text="Ships left in late August."))
    evidence_service.link_evidence(LinkInput(claim_id=c, evidence_id=ev, relationship="supports"))
    evidence_service.set_verification(VerificationInput(claim_id=c, status="supported", confidence="medium",
                                                        rationale="Page 12."))
    with session_scope() as s:
        s.add(User(email="person@example.test", display_name="Person", role="editor", is_active=False))
    reset_engine_cache()
    return url


def _fresh_sqlite(tmp_path, name="target.db"):
    url = f"sqlite:///{tmp_path / name}"
    command.upgrade(alembic_config(url), "head")
    return url


def test_sqlite_to_sqlite_copy_validates(populated_sqlite, tmp_path):
    target = _fresh_sqlite(tmp_path)
    report = migrate(populated_sqlite, target)
    assert report.ok, [t for t in report.tables if not t.ok]
    by = {t.table: t for t in report.tables}
    assert by["claims"].target_rows == 1 and by["claim_evidence"].target_rows == 1
    assert by["source_registry_entries"].target_rows == 1, "seed row replaced by the source's copy, not duplicated"
    eng = create_engine(target)
    with eng.connect() as c:
        row = c.execute(text("select verification_status, confidence_rationale from claims")).one()
        assert row == ("supported", "Page 12.")
        assert c.execute(text("select subject_categories from research_sessions")).scalar() in ('["History", "Economy"]',
                                                                                                 '["History","Economy"]')


def test_dry_run_writes_nothing(populated_sqlite, tmp_path):
    target = _fresh_sqlite(tmp_path)
    report = migrate(populated_sqlite, target, dry_run=True)
    assert report.dry_run and all(t.target_rows == 0 for t in report.tables)
    with create_engine(target).connect() as c:
        assert c.execute(text("select count(*) from claims")).scalar() == 0


def test_refuses_non_empty_target_and_revision_mismatch(populated_sqlite, tmp_path):
    with pytest.raises(MigrationAbort, match="already has"):
        migrate(populated_sqlite, populated_sqlite)
    older = f"sqlite:///{tmp_path / 'older.db'}"
    command.upgrade(alembic_config(older), "0007")
    with pytest.raises(MigrationAbort, match="Revision mismatch"):
        migrate(populated_sqlite, older)
    unmigrated = f"sqlite:///{tmp_path / 'blank.db'}"
    with pytest.raises(MigrationAbort, match="migrated first"):
        migrate(populated_sqlite, unmigrated)


@pytest.mark.skipif(not os.environ.get("RR_TEST_POSTGRES_URL"), reason="needs RR_TEST_POSTGRES_URL")
def test_sqlite_to_postgres(populated_sqlite):
    target = os.environ["RR_TEST_POSTGRES_URL"]  # schema reset + migrated by fixtures below
    command.upgrade(alembic_config(target), "head")
    report = migrate(populated_sqlite, target)
    assert report.ok and report.sequences_reset >= 20
    eng = create_engine(target)
    with eng.begin() as c:
        tz = c.execute(text("select created_at from claims")).scalar()
        assert tz.tzinfo is not None, "timestamps stored as timestamptz in UTC"
        assert c.execute(text("select is_active from users where email='person@example.test'")).scalar() is False
        next_id = c.execute(text("insert into claims (research_session_id, claim_text, claim_type, verification_status, "
                                 "confidence_level, origin, created_at, updated_at) values (1, 'x', 'factual', "
                                 "'unsupported', 'unassessed', 'manual', now(), now()) returning id")).scalar()
        assert next_id == 2, "sequence reset to continue after copied ids"
