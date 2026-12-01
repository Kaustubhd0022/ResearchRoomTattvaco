import pytest
from pydantic import ValidationError

from schemas.research import ProjectInput, ResearchInput, first_error
from services.research_service import find_integrity_issues


def test_research_input_cleans_and_defaults():
    data = ResearchInput(title="  Ports ", research_question="How did monsoons shape trade?",
                         purpose="  ", geographic_scope="", subject_categories=["History", " History", "", "Economy"])
    assert data.title == "Ports"
    assert data.purpose is None and data.geographic_scope is None
    assert data.subject_categories == ["History", "Economy"]
    assert data.desired_depth.value == "standard"


@pytest.mark.parametrize("kwargs", [
    {"title": "", "research_question": "A long enough question?"},
    {"title": "Ok title", "research_question": "short"},
    {"title": "Ok title", "research_question": "A long enough question?", "desired_depth": "bottomless"},
])
def test_research_input_rejects_invalid(kwargs):
    with pytest.raises(ValidationError) as info:
        ResearchInput(**kwargs)
    assert first_error(info.value)


def test_project_input():
    assert ProjectInput(title="Film", description=" ").description is None
    with pytest.raises(ValidationError):
        ProjectInput(title="x")


CLEAN_PLAN = {
    "main_question": "How did monsoon timing shape trade?",
    "objectives": ["Identify sailing windows"],
    "supporting_questions": ["Which months did ships depart?"],
    "search_themes": ["monsoon trade Malabar"],
    "source_priorities": [{"source_category": "state archive customs records", "rationale": "Timing data"}],
    "known_uncertainties": ["Colonial records may be biased"],
    "sensitivity_notes": [],
    "suggested_workflow": ["Search secondary literature"],
}


def test_clean_plan_has_no_issues():
    assert find_integrity_issues(CLEAN_PLAN) == []


@pytest.mark.parametrize("text,expected", [
    ("See https://example.org/archive", "web address"),
    ("Published as 10.1080/0026320 in a journal", "DOI"),
    ("Smith et al. argue this", "et al."),
    ("As shown (Sharma, 1998) earlier", "author–year"),
    ('He wrote "the winds turned and the merchants departed with spices"', "quotation"),
    ("ISBN 978-0-00-000000-0", "ISBN"),
])
def test_citation_like_content_flagged(text, expected):
    plan = {**CLEAN_PLAN, "objectives": ["fine", text]}
    issues = find_integrity_issues(plan)
    assert len(issues) == 1
    assert expected in issues[0]
    assert "Objectives #2" in issues[0]


def test_nested_source_priority_flagged():
    plan = {**CLEAN_PLAN, "source_priorities": [{"source_category": "www.archive.example",
                                                 "rationale": "x"}]}
    [issue] = find_integrity_issues(plan)
    assert "Source priorities #1 › source category" in issue
