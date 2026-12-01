"""Research sessions, plans (with a fake LLM), projects and audit trail."""

import pytest

from config import load_settings
from core.database import session_scope
from core.enums import PlanReviewStatus
from core.exceptions import AIServiceError
from core.models import AIUsageLog, AuditLog, ResearchPlan, ResearchSession
from integrations.llm import LLMResult, LLMUsage
from prompts.research_plan import ResearchPlanOutput
from schemas.research import ProjectInput, ResearchInput
from services import project_service, research_service
from services.llm_service import LLMService
from tests.unit.test_research_inputs import CLEAN_PLAN


class FakePlanner:
    provider = "fake"

    def __init__(self, plan=CLEAN_PLAN, error=None):
        self.plan, self.error, self.calls = plan, error, []

    def generate_structured(self, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        return LLMResult(ResearchPlanOutput(**self.plan), "fake-model", "r1", LLMUsage(100, 200, 300), 12)


@pytest.fixture
def llm(monkeypatch, migrated_db):
    monkeypatch.setenv("OPENAI_MODEL", "fake-model")
    return lambda client: LLMService(client, load_settings())


def make_session(**overrides) -> int:
    data = dict(title="Monsoon ports", research_question="How did monsoon timing shape trade?",
                subject_categories=["History"], desired_depth="quick_scan")
    data.update(overrides)
    return research_service.create_session(ResearchInput(**data))


def audit_actions():
    with session_scope() as s:
        return [a.action for a in s.query(AuditLog).order_by(AuditLog.id)]


def test_create_and_get_session(migrated_db):
    project_id = project_service.create_project(ProjectInput(title="Coastal series", project_type="limited_series"))
    sid = make_session(project_id=project_id, geographic_scope="Malabar")
    detail = research_service.get_session(sid)
    assert detail.status == "draft"
    assert detail.project_title == "Coastal series"
    assert detail.subject_categories == ["History"]
    assert detail.desired_depth == "quick_scan"
    assert research_service.session_choices() == [(sid, "Monsoon ports")]
    assert audit_actions() == ["project.created", "research_session.created"]


def test_session_with_unknown_project_rejected(migrated_db):
    with pytest.raises(research_service.NotFoundError):
        make_session(project_id=999)


def test_get_missing_session(migrated_db):
    with pytest.raises(research_service.NotFoundError):
        research_service.get_session(42)


def test_generate_plan_stores_unreviewed_ai_plan(llm):
    sid = make_session()
    client = FakePlanner()
    plan = research_service.generate_plan(sid, llm(client))

    assert plan.version == 1 and plan.is_ai_generated
    assert plan.review_status == "unreviewed"
    assert plan.model == "fake-model" and plan.prompt == "research_plan v1"
    assert plan.plan["search_themes"] == ["monsoon trade Malabar"]
    assert plan.integrity_warnings == []
    assert "Desired depth: quick scan" in client.calls[0]["input_text"]
    assert "Subject categories: History" in client.calls[0]["input_text"]
    assert research_service.get_session(sid).status == "planning"

    with session_scope() as s:
        stored = s.query(ResearchPlan).one()
        usage = s.get(AIUsageLog, stored.ai_usage_log_id)
        assert usage.research_session_id == sid and usage.operation == "research_plan"
    assert "research_plan.generated" in audit_actions()


def test_regenerating_creates_new_version(llm):
    sid = make_session()
    research_service.generate_plan(sid, llm(FakePlanner()))
    second = research_service.generate_plan(sid, llm(FakePlanner()))
    assert second.version == 2
    assert research_service.latest_plan(sid).version == 2


def test_plan_with_citations_is_flagged_not_hidden(llm):
    sid = make_session()
    dirty = {**CLEAN_PLAN, "objectives": ["Read Smith et al. (2001) at https://example.org"]}
    plan = research_service.generate_plan(sid, llm(FakePlanner(dirty)))
    assert len(plan.integrity_warnings) >= 2
    assert plan.plan["objectives"] == dirty["objectives"], "content kept as returned, for the reviewer"


def test_failed_generation_stores_nothing(llm):
    sid = make_session()
    with pytest.raises(AIServiceError):
        research_service.generate_plan(sid, llm(FakePlanner(error=AIServiceError("down"))))
    assert research_service.latest_plan(sid) is None
    assert research_service.get_session(sid).status == "draft"


def test_accept_and_reject(llm):
    sid = make_session()
    plan = research_service.generate_plan(sid, llm(FakePlanner()))
    accepted = research_service.review_plan(plan.id, PlanReviewStatus.ACCEPTED)
    assert accepted.review_status == "accepted" and accepted.reviewed_at is not None
    assert research_service.get_session(sid).status == "in_progress"

    second = research_service.generate_plan(sid, llm(FakePlanner()))
    rejected = research_service.review_plan(second.id, PlanReviewStatus.REJECTED)
    assert rejected.review_status == "rejected"
    assert research_service.get_session(sid).status == "in_progress"
    assert {"research_plan.accepted", "research_plan.rejected"} <= set(audit_actions())


def test_review_requires_a_decision(llm):
    sid = make_session()
    plan = research_service.generate_plan(sid, llm(FakePlanner()))
    with pytest.raises(ValueError):
        research_service.review_plan(plan.id, PlanReviewStatus.UNREVIEWED)


def test_session_categories_default_for_existing_rows(migrated_db):
    with session_scope() as s:
        s.add(ResearchSession(title="t", research_question="q"))
    with session_scope() as s:
        rs = s.query(ResearchSession).one()
        assert rs.subject_categories == [] and rs.desired_depth == "standard"
