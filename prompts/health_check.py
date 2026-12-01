"""Connectivity check: proves key, model, structured output and usage logging work end to end."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from prompts.base import PromptTemplate


class HealthCheckOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]


HEALTH_CHECK = PromptTemplate(
    name="health_check",
    version=1,
    description="Minimal structured-output call used by Settings → Test connection.",
    instructions=(
        "You are a connectivity check for a research application. "
        "Respond only with the requested structured output."
    ),
    input_template="Return status ok.",
    output_schema=HealthCheckOutput,
)
