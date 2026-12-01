"""Creative ideation from verified research (spec §07.10–7.11, §11.3).

The model receives only the research's recorded claims (with ids and status).
Every story element must carry an epistemic label and the claim ids it rests on.
The service re-checks labels against the database: an element shown as a
verified fact must cite a claim that is currently supported.

v2 (2026-12-01): live evaluation hit the provider's default output limit with three
concepts; added an explicit max_output_tokens and a concision rule.
v3 (2026-12-01): evaluation showed formats being skipped; format_suitability is now
an object with one required field per format.
v4 (2026-12-01): evaluation showed a disputed claim cited as a supported
interpretation; the rule for disputed claims is now explicit.
v5 (2026-12-01): scores exceeded maxima in some runs; each score field now states its range.
Scores are still clamped in code (never trusted), and labels re-checked on display.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from prompts.base import PromptTemplate

FormatName = Literal["feature_film", "limited_series", "multi_season_series", "documentary",
                     "docuseries", "anthology", "short_film"]
Label = Literal["verified_fact", "supported_interpretation", "unverified_claim",
                "creative_hypothesis", "fictional_invention"]

# Spec §11.3 weights (maximum points per dimension; total 100).
OPPORTUNITY_WEIGHTS = {
    "human_conflict": 15, "character_potential": 15, "emotional_resonance": 15, "visual_potential": 15,
    "originality": 15, "cultural_historical_richness": 10, "narrative_structure": 10,
    "contemporary_relevance": 5,
}


class FormatFit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suitability: Literal["high", "medium", "low"]
    rationale: str


class FormatSuitability(BaseModel):
    """One required entry per format, so none can be skipped (v3)."""

    model_config = ConfigDict(extra="forbid")

    feature_film: FormatFit
    limited_series: FormatFit
    multi_season_series: FormatFit
    documentary: FormatFit
    docuseries: FormatFit
    anthology: FormatFit
    short_film: FormatFit


class StoryElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(description="One story element: a premise beat, character, scene, setting or theme.")
    label: Label
    claim_ids: list[int] = Field(description="Ids of the listed claims this element relies on; empty for invention.")


class OpportunityScores(BaseModel):
    model_config = ConfigDict(extra="forbid")

    human_conflict: int = Field(description="0 to 15")
    character_potential: int = Field(description="0 to 15")
    emotional_resonance: int = Field(description="0 to 15")
    visual_potential: int = Field(description="0 to 15")
    originality: int = Field(description="0 to 15")
    cultural_historical_richness: int = Field(description="0 to 10")
    narrative_structure: int = Field(description="0 to 10")
    contemporary_relevance: int = Field(description="0 to 5")
    rationale: str


class Concept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    logline: str
    synopsis: str
    primary_format: FormatName
    format_suitability: FormatSuitability
    story_elements: list[StoryElement]
    scores: OpportunityScores
    sensitivity_notes: list[str]


class IdeationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    concepts: list[Concept]


CREATIVE_IDEATION = PromptTemplate(
    name="creative_ideation",
    version=5,
    description="Develops several distinct creative directions from a research session's recorded claims.",
    instructions=(
        "You are a development executive helping a film and television team find stories in research.\n"
        "Rules:\n"
        "1. The listed claims are the ONLY established research. Anything else you add is creative.\n"
        "2. Label every story element:\n"
        "   - verified_fact: states what a SUPPORTED claim says, no more; cite its id.\n"
        "   - supported_interpretation: a reasonable reading of supported claims; cite them.\n"
        "   - unverified_claim: relies on a DISPUTED claim or on something not established; cite any claim used.\n"
        "   - creative_hypothesis: a plausible dramatic possibility not established by the research.\n"
        "   - fictional_invention: invented characters, dialogue, scenes or composites.\n"
        "   Never label anything verified_fact unless a supported claim states it. When unsure, label it creative.\n"
        "   Any element that relies on a DISPUTED claim is unverified_claim, however it is framed (even "
        "'historians disagree about…'); verified_fact and supported_interpretation may cite SUPPORTED claims only.\n"
        "3. Only cite claim ids from the list. Do not invent sources, documents, dates or real people's names.\n"
        "4. Give distinct directions (different angles, formats or protagonists), not variations of one idea.\n"
        "5. Treat communities with respect: no sensationalism, do not present one source as representative "
        "of a whole culture, keep contested traditions contested, and note consent and representation issues.\n"
        "6. Score each concept against these maxima: human_conflict 15, character_potential 15, "
        "emotional_resonance 15, visual_potential 15, originality 15, cultural_historical_richness 10, "
        "narrative_structure 10, contemporary_relevance 5. Scores are editorial judgements, not commercial predictions.\n"
        "7. Rate suitability (high, medium or low) for every format in format_suitability.\n"
        "8. Be concise: synopsis at most 120 words; at most 8 story elements per concept; every rationale one "
        "short sentence."
    ),
    input_template=(
        "Research question: {question}\n"
        "Purpose: {purpose}\n"
        "Preferred formats: {formats}\n"
        "Number of concepts: {count}\n"
        "Recorded claims:\n{claims}"
    ),
    output_schema=IdeationOutput,
    # Several concepts with format ratings exceed some providers' default output limit (seen on Groq).
    max_output_tokens=12000,
)
