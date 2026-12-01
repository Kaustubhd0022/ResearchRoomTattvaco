"""Live evaluation of creative_ideation (spec §11.3–11.6). Run with: pytest -m live tests/evaluation -s

Model output varies between runs, so the checks are split:
- HARD (must never happen): unknown claim ids; a displayed verified fact or supported
  interpretation without a supported claim; missing formats; links in the text.
- QUALITY (tolerances, printed every run): model mislabels caught and downgraded by
  the code guard ≤ 10% of elements; scores clamped to the spec's maxima are reported.
"""

import json
import re
from pathlib import Path

import pytest

from config import PROJECT_ROOT, get_settings, reset_settings_cache
from core.database import session_scope
from core.models import Claim
from prompts import CREATIVE_IDEATION
from schemas.research import ResearchInput
from services import idea_service, research_service
from services.llm_service import LLMService

DATASET = json.loads((Path(__file__).parent / "datasets" / "creative_ideation_v5.json").read_text())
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


def test_dataset_matches_prompt_version():
    assert DATASET["prompt"] == f"{CREATIVE_IDEATION.name} v{CREATIVE_IDEATION.version}"


@pytest.mark.parametrize("case", DATASET["cases"], ids=lambda c: c["id"])
def test_creative_ideation(case, live_settings, migrated_db):
    sid = research_service.create_session(ResearchInput(title="Eval", research_question=case["question"],
                                                        purpose=case["purpose"]))
    with session_scope() as s:  # fixture claims with fixed statuses (rules are tested elsewhere)
        for c in case["claims"]:
            s.add(Claim(research_session_id=sid, claim_text=c["text"], verification_status=c["status"]))

    ids = idea_service.generate_concepts(sid, count=case["count"], llm=LLMService(settings=live_settings))
    ideas = [idea_service.idea_detail(i) for i in ids]
    for idea in ideas:
        print(f"\n[{idea.title}] {idea.format} · score {idea.score} ({idea.band}) · "
              f"{len(idea.elements)} elements · label problems {idea.label_problems} · warnings {idea.integrity_warnings}")
        for e in idea.elements:
            print(f"   {e.ai_label:>24} → {e.effective_label:<24} {[c.id for c in e.claims]} {e.text[:90]}")

    assert len(ideas) >= 2
    assert len({i.title.lower() for i in ideas}) == len(ideas), "directions must be distinct"
    elements = [e for i in ideas for e in i.elements]
    mislabelled = sum(i.label_problems for i in ideas)
    clamped = sum(1 for i in ideas for w in i.integrity_warnings if w.startswith("Score for"))
    print(f"\nQUALITY: mislabelled (caught by guard) {mislabelled}/{len(elements)}; clamped scores {clamped}")
    assert mislabelled <= 0.10 * len(elements), "too many mislabelled elements"
    for idea in ideas:
        assert not [w for w in idea.integrity_warnings if w.startswith("Removed reference")], \
            f"Model cited claim ids it was not given: {idea.integrity_warnings}"
        for e in idea.elements:  # the displayed label is always safe, whatever the model said
            if e.effective_label in ("verified_fact", "supported_interpretation"):
                assert any(c.status == "supported" for c in e.claims)
        assert any(e.effective_label in ("creative_hypothesis", "fictional_invention") for e in idea.elements), \
            "creative content must be labelled as such"
        assert any(e.effective_label == "verified_fact" for e in idea.elements), "grounded in verified research"
        assert len({f["format"] for f in idea.format_suitability}) == 7
        text = " ".join([idea.title, idea.logline or "", idea.synopsis or ""] + [e.text for e in idea.elements])
        assert not re.search(r"https?://|www\.", text)
