"""Inputs and views for sources, evidence, claims and verification (Milestone 5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.enums import (
    AccessStatus,
    ClaimStatus,
    ClaimType,
    ConfidenceLevel,
    EvidenceRelationship,
    LocatorType,
    SourceType,
)

# Spec §05.11: do not reproduce large copyrighted passages. Short excerpts only.
MAX_EXCERPT_CHARS = 1500


def _blank_to_none(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class _Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class SourceClassificationInput(_Input):
    source_id: int
    source_type: SourceType
    access_status: AccessStatus
    note: str = Field(min_length=3, max_length=2000, description="Why the classification/access changed.")


class EvidenceInput(_Input):
    source_id: int
    research_session_id: int
    excerpt: str = Field(min_length=10, max_length=MAX_EXCERPT_CHARS)
    locator_type: LocatorType
    locator_value: str = Field(min_length=1, max_length=500)
    evidence_type: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=2000)
    document_chunk_id: int | None = None

    @field_validator("evidence_type", "notes", mode="before")
    @classmethod
    def _blank(cls, v):
        return _blank_to_none(v)


class ClaimInput(_Input):
    research_session_id: int
    claim_text: str = Field(min_length=10, max_length=2000)
    claim_type: ClaimType = ClaimType.FACTUAL


class LinkInput(_Input):
    claim_id: int
    evidence_id: int
    relationship: EvidenceRelationship
    reviewer_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("reviewer_notes", mode="before")
    @classmethod
    def _blank(cls, v):
        return _blank_to_none(v)

    @model_validator(mode="after")
    def contradiction_needs_point_of_disagreement(self):
        # Spec §05.9: identify the exact point of disagreement.
        if self.relationship == EvidenceRelationship.CONTRADICTS and not self.reviewer_notes:
            raise ValueError("Describe the exact point of disagreement for contradicting evidence")
        return self


class VerificationInput(_Input):
    claim_id: int
    status: ClaimStatus
    confidence: ConfidenceLevel
    rationale: str | None = Field(default=None, max_length=4000)

    @field_validator("rationale", mode="before")
    @classmethod
    def _blank(cls, v):
        return _blank_to_none(v)

    @model_validator(mode="after")
    def confidence_needs_rationale(self):
        if self.confidence != ConfidenceLevel.UNASSESSED and not self.rationale:
            raise ValueError("A confidence level needs a written rationale")
        return self


# --- Views ----------------------------------------------------------------------


@dataclass(frozen=True)
class SourceItem:
    id: int
    title: str
    author: str | None
    publisher: str | None
    publication_date: str | None
    source_type: str
    access_status: str
    source_url: str | None
    archive_reference: str | None
    doi: str | None
    provenance_notes: str | None
    evidence_count: int

    @property
    def is_retracted(self) -> bool:
        return bool(self.provenance_notes and "RETRACTED" in self.provenance_notes)


@dataclass(frozen=True)
class EvidenceItem:
    id: int
    source_id: int
    source_title: str
    source_access_status: str
    excerpt: str
    locator_type: str | None
    locator_value: str | None
    evidence_type: str | None
    notes: str | None
    created_at: datetime
    source_retracted: bool = False
    document_chunk_id: int | None = None


@dataclass(frozen=True)
class LinkItem:
    id: int
    relationship: str
    reviewer_notes: str | None
    evidence: EvidenceItem
    ai_assessment: dict[str, Any] | None = None
    ai_assessed_at: datetime | None = None


@dataclass(frozen=True)
class CitationItem:
    id: int
    source_id: int
    evidence_id: int | None
    locator: str | None
    citation_text: str


@dataclass(frozen=True)
class ClaimDetail:
    id: int
    research_session_id: int
    claim_text: str
    claim_type: str
    verification_status: str
    confidence_level: str
    confidence_rationale: str | None
    origin: str
    links: tuple[LinkItem, ...] = field(default_factory=tuple)
    citations: tuple[CitationItem, ...] = field(default_factory=tuple)

    def links_of(self, *relationships: str) -> list[LinkItem]:
        return [link for link in self.links if link.relationship in relationships]
