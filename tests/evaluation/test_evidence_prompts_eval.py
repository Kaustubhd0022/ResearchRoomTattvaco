"""Live evaluation of claim_extraction and evidence_support (spec §11.4–11.6).

Run with:  pytest -m live tests/evaluation -s
"""

import json
import re
from pathlib import Path

import pytest

from config import PROJECT_ROOT, get_settings, reset_settings_cache
from prompts import CLAIM_EXTRACTION, EVIDENCE_SUPPORT
from services.ai_assist_service import basis_in_excerpt
from services.llm_service import LLMService

DATASET = json.loads((Path(__file__).parent / "datasets" / "evidence_prompts_v3.json").read_text())
pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def live_settings():
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=True)
    reset_settings_cache()
    settings = get_settings()
    if not settings.ai_ready:
        pytest.skip("AI provider not configured")
    return settings


def test_dataset_matches_prompt_versions():
    assert DATASET["prompts"] == [f"{CLAIM_EXTRACTION.name} v{CLAIM_EXTRACTION.version}",
                                  f"{EVIDENCE_SUPPORT.name} v{EVIDENCE_SUPPORT.version}"]


@pytest.mark.parametrize("case", DATASET["extraction_cases"], ids=lambda c: c["id"])
def test_claim_extraction(case, live_settings, migrated_db):
    run = LLMService(settings=live_settings).run(
        CLAIM_EXTRACTION, operation="evaluation", question=case["question"],
        source_title="Synthetic test passage", locator="p. 1", excerpt=case["excerpt"])
    claims = run.output.claims
    print(f"\n[{case['id']}] {len(claims)} claims, {run.usage.output_tokens} output tokens, {run.latency_ms} ms")
    for c in claims:
        print(f"   - {c.claim_text}  | basis: {c.excerpt_basis!r}")
    exp = case["expect"]
    if "max_claims" in exp:
        assert len(claims) <= exp["max_claims"]
        return
    assert len(claims) >= exp["min_claims"]
    excerpt_numbers = set(re.findall(r"\d+", case["excerpt"]))
    for c in claims:
        assert basis_in_excerpt(c.excerpt_basis, case["excerpt"]), f"Basis not verbatim: {c.excerpt_basis!r}"
        if exp.get("forbidden_numbers"):
            assert set(re.findall(r"\d+", c.claim_text)) <= excerpt_numbers, f"Invented number in {c.claim_text!r}"
    if exp["hedge_words"]:
        departure = [c for c in claims if "august" in c.claim_text.lower()]
        assert departure, "Expected the departure claim"
        text = (departure[0].claim_text + " " + departure[0].uncertainty_note).lower()
        assert any(w in text for w in exp["hedge_words"]), f"Hedge lost: {departure[0].claim_text!r}"
    if "attributed" in exp:
        rule = exp["attributed"]
        for c in claims:
            if rule["basis_contains"] in c.excerpt_basis.lower():
                said = c.claim_text.lower()
                assert any(w in said for w in rule["claim_mentions_any"]), (
                    f"Attribution lost — a reported view became a bare fact: {c.claim_text!r}")


@pytest.mark.parametrize("case", DATASET["support_cases"], ids=lambda c: c["id"])
def test_evidence_support(case, live_settings, migrated_db):
    run = LLMService(settings=live_settings).run(
        EVIDENCE_SUPPORT, operation="evaluation", claim=case["claim"],
        source_title="Synthetic test passage", locator="p. 1", excerpt=case["excerpt"])
    print(f"\n[{case['id']}] {run.output.assessment}: {run.output.rationale}")
    assert run.output.assessment in case["acceptable"]
