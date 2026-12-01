"""Validated inputs for creating research sessions and projects."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.enums import ProductionFormat, ResearchDepth


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = " ".join(value.split()) if "\n" not in value else value.strip()
    return value or None


class ResearchInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=300)
    research_question: str = Field(min_length=10, max_length=5000)
    purpose: str | None = Field(default=None, max_length=5000)
    geographic_scope: str | None = Field(default=None, max_length=300)
    historical_period: str | None = Field(default=None, max_length=300)
    subject_categories: list[str] = Field(default_factory=list, max_length=20)
    desired_depth: ResearchDepth = ResearchDepth.STANDARD
    project_id: int | None = None

    @field_validator("purpose", "geographic_scope", "historical_period", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return _clean(v) if isinstance(v, str) else v

    @field_validator("subject_categories")
    @classmethod
    def dedupe_categories(cls, v: list[str]) -> list[str]:
        seen: list[str] = []
        for item in (x.strip() for x in v):
            if item and item not in seen:
                seen.append(item[:100])
        return seen


class ProjectInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=2, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    project_type: ProductionFormat = ProductionFormat.UNDECIDED

    @field_validator("description", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return _clean(v) if isinstance(v, str) else v


def first_error(exc) -> str:
    """Human-readable first validation error from a pydantic ValidationError."""
    err = exc.errors()[0]
    field = ".".join(str(p) for p in err.get("loc", ())) or "input"
    msg = str(err.get("msg", "invalid value")).removeprefix("Value error, ")
    return msg if field == "input" else f"{field.replace('_', ' ').capitalize()}: {msg}"
