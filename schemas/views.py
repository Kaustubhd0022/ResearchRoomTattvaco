"""Read-only view models passed from services to the UI.

Pages never receive ORM objects. Every view carries ``is_sample`` so that
components can stamp design-preview content unmistakably (see ui/demo.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class ProjectView:
    id: int
    title: str
    description: str | None
    project_type: str
    status: str
    updated_at: datetime | None
    session_count: int = 0
    is_sample: bool = False


@dataclass(frozen=True)
class SessionView:
    id: int
    title: str
    research_question: str
    status: str
    geographic_scope: str | None
    historical_period: str | None
    updated_at: datetime | None
    claim_count: int = 0
    is_sample: bool = False


@dataclass(frozen=True)
class DiscoveryView:
    id: int
    title: str
    summary: str | None
    category: str | None
    relevance_score: int | None
    novelty_score: int | None
    status: str
    created_at: datetime | None
    is_sample: bool = False


@dataclass(frozen=True)
class SourceView:
    id: int
    title: str
    author: str | None
    publisher: str | None
    publication_date: str | None
    source_type: str
    access_status: str
    source_url: str | None
    archive_reference: str | None
    access_date: date | None
    evidence_count: int = 0
    is_sample: bool = False


@dataclass(frozen=True)
class EvidenceView:
    id: int
    excerpt: str
    locator_type: str | None
    locator_value: str | None
    source_title: str
    relationship_type: str | None = None
    is_sample: bool = False


@dataclass(frozen=True)
class ClaimView:
    id: int
    claim_text: str
    claim_type: str
    verification_status: str
    confidence_level: str
    confidence_rationale: str | None
    session_title: str | None
    evidence: tuple[EvidenceView, ...] = field(default_factory=tuple)
    citation_count: int = 0
    is_sample: bool = False

    @property
    def has_contradicting_evidence(self) -> bool:
        return any(e.relationship_type == "contradicts" for e in self.evidence)


@dataclass(frozen=True)
class DossierView:
    id: int
    title: str
    version: int
    status: str
    session_title: str | None
    updated_at: datetime | None
    is_sample: bool = False


@dataclass(frozen=True)
class IdeaView:
    id: int
    title: str
    logline: str | None
    format: str
    creative_status: str
    score: int | None
    linked_claim_count: int = 0
    is_sample: bool = False


@dataclass(frozen=True)
class LibraryCounts:
    dossiers: int = 0
    sources: int = 0
    claims: int = 0
    evidence: int = 0
    ideas: int = 0
    projects: int = 0
    discoveries: int = 0
