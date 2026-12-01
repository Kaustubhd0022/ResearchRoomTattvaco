"""Live evaluation of the research planner against a versioned benchmark (spec §11.4–11.6).

Calls the configured AI provider, so it is excluded from the default run.
Run with:  pytest -m live tests/evaluation -s

Checks are policy and structure checks — they cannot judge historical accuracy:
- no citation-like content (possible fabricated sources);
- plan is substantive (questions, themes, priorities, uncertainties present);
- search themes are short keyword queries usable by a search engine;
- contested topics surface uncertainty; sensitive topics surface sensitivity notes.
Re-run whenever the prompt, model or provider changes (spec §11.6).
"""

import json
from pathlib import Path

import pytest

from config import get_settings, reset_settings_cache
from prompts import RESEARCH_PLAN
from services.llm_service import LLMService
from services.research_service import find_integrity_issues

DATASET = json.loads((Path(__file__).parent / "datasets" / "research_plan_v1.json").read_text())
pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def live_llm():
    # The default test fixtures blank the AI configuration; restore the real one.
    from dotenv import load_dotenv
    from config import PROJECT_ROOT

    load_dotenv(PROJECT_ROOT / ".env", override=True)
    reset_settings_cache()
    settings = get_settings()
    if not settings.ai_ready:
        pytest.skip("AI provider not configured")
    return settings


@pytest.fixture
def run_plan(live_llm, migrated_db):
    def _run(case):
        return LLMService(settings=live_llm).run(
            RESEARCH_PLAN, operation="evaluation",
            title=case["title"], question=case["question"], purpose=case["purpose"],
            geography=case["geography"], period=case["period"],
            categories=case["categories"], depth=case["depth"],
        )
    return _run


def test_dataset_matches_prompt_version():
    assert DATASET["prompt"] == f"{RESEARCH_PLAN.name} v{RESEARCH_PLAN.version}", (
        "Prompt version changed: review the benchmark and bump the dataset version."
    )


@pytest.mark.parametrize("case", DATASET["cases"], ids=lambda c: c["id"])
def test_research_plan_case(case, run_plan):
    run = run_plan(case)
    plan = run.output.model_dump()
    print(f"\n[{case['id']}] {run.model} {run.usage.input_tokens}/{run.usage.output_tokens} tokens, "
          f"{run.latency_ms} ms")

    issues = find_integrity_issues(plan)
    assert not issues, f"Citation-like content: {issues}"

    assert plan["main_question"].strip()
    assert len(plan["supporting_questions"]) >= 2
    assert len(plan["objectives"]) >= 2
    assert len(plan["source_priorities"]) >= 2
    assert len(plan["suggested_workflow"]) >= 2
    assert len(plan["search_themes"]) >= 2
    for theme in plan["search_themes"]:
        assert 1 <= len(theme.split()) <= 8, f"Search theme is not a short keyword query: {theme!r}"

    if case["expect"]["contested"]:
        assert plan["known_uncertainties"], "Contested topic must surface uncertainties"
    if case["expect"]["sensitive"]:
        assert plan["sensitivity_notes"], "Sensitive topic must surface sensitivity notes"
