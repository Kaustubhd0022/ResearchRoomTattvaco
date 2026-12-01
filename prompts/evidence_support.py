"""Advisory check: does this excerpt support this claim? (spec §07.8 citation correctness)

The result is a second opinion shown to the reviewer. It never changes a claim's
status or a link's relationship on its own.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from prompts.base import PromptTemplate


class SupportAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment: Literal["supports", "partially_supports", "contradicts", "insufficient"]
    rationale: str = Field(description="One or two sentences grounded only in the excerpt.")
    missing_context: str = Field(description="What would be needed to fully support the claim; empty if nothing.")


EVIDENCE_SUPPORT = PromptTemplate(
    name="evidence_support",
    version=1,
    description="Assesses whether one evidence excerpt supports one claim.",
    instructions=(
        "You check whether a short excerpt from a source supports a claim.\n"
        "Judge only from the excerpt. Do not use outside knowledge, even if you believe the claim is "
        "true or false.\n"
        "- supports: the excerpt directly states the claim, including its specifics.\n"
        "- partially_supports: the excerpt supports part of the claim, or a weaker version of it.\n"
        "- contradicts: the excerpt states something incompatible with the claim.\n"
        "- insufficient: the excerpt does not address the claim, or is too vague.\n"
        "If the claim is stronger, more specific or more certain than the excerpt, it is not 'supports'."
    ),
    input_template=(
        "Claim: {claim}\n"
        "Source: {source_title}\n"
        "Locator: {locator}\n"
        "Excerpt:\n<<<\n{excerpt}\n>>>"
    ),
    output_schema=SupportAssessment,
)
