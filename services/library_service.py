"""Read-only access to workspace content, returned as view models.

Everything here reflects what is actually stored. Creating and editing content
is delivered by later milestones (research engine, evidence centre, idea lab).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from core.database import session_scope
from core.models import Claim, DiscoveryItem, Dossier, Evidence, Idea, Project, Source
from repositories import library_repository as repo
from schemas.views import (
    ClaimView,
    DiscoveryView,
    DossierView,
    EvidenceView,
    IdeaView,
    LibraryCounts,
    ProjectView,
    SessionView,
    SourceView,
)


def library_counts() -> LibraryCounts:
    with session_scope() as s:
        return LibraryCounts(
            dossiers=repo.count_rows(s, Dossier),
            sources=repo.count_rows(s, Source),
            claims=repo.count_rows(s, Claim),
            evidence=repo.count_rows(s, Evidence),
            ideas=repo.count_rows(s, Idea),
            projects=repo.count_rows(s, Project),
            discoveries=repo.count_rows(s, DiscoveryItem),
        )


def list_projects() -> list[ProjectView]:
    with session_scope() as s:
        return [
            ProjectView(p.id, p.title, p.description, p.project_type, p.status, p.updated_at, n)
            for p, n in repo.list_projects(s)
        ]


def list_sessions() -> list[SessionView]:
    with session_scope() as s:
        return [
            SessionView(
                r.id, r.title, r.research_question, r.status,
                r.geographic_scope, r.historical_period, r.updated_at, n,
            )
            for r, n in repo.list_sessions(s)
        ]


def list_discoveries(
    categories: Iterable[str] | None = None, statuses: Iterable[str] | None = None
) -> list[DiscoveryView]:
    with session_scope() as s:
        return [
            DiscoveryView(
                d.id, d.title, d.summary, d.category, d.relevance_score,
                d.novelty_score, d.status, d.created_at,
            )
            for d in repo.list_discoveries(s, categories, statuses)
        ]


def discovery_categories() -> list[str]:
    with session_scope() as s:
        return repo.discovery_categories(s)


def list_sources() -> list[SourceView]:
    with session_scope() as s:
        return [
            SourceView(
                src.id, src.title, src.author, src.publisher, src.publication_date,
                src.source_type, src.access_status, src.source_url,
                src.archive_reference, src.access_date, n,
            )
            for src, n in repo.list_sources(s)
        ]


def _to_claim_views(session, rows) -> list[ClaimView]:
    evidence_by_claim: dict[int, list[EvidenceView]] = defaultdict(list)
    for claim_id, relationship, ev, source_title in repo.evidence_for_claims(
        session, [c.id for c, _, _ in rows]
    ):
        evidence_by_claim[claim_id].append(
            EvidenceView(ev.id, ev.excerpt, ev.locator_type, ev.locator_value, source_title, relationship)
        )
    return [
        ClaimView(
            c.id, c.claim_text, c.claim_type, c.verification_status, c.confidence_level,
            c.confidence_rationale, session_title, tuple(evidence_by_claim[c.id]), citations,
        )
        for c, session_title, citations in rows
    ]


def list_claims(statuses: Iterable[str] | None = None) -> list[ClaimView]:
    with session_scope() as s:
        return _to_claim_views(s, repo.list_claims(s, statuses))


def list_contradictions() -> list[ClaimView]:
    with session_scope() as s:
        return _to_claim_views(s, repo.list_contradiction_claims(s))


def list_dossiers() -> list[DossierView]:
    with session_scope() as s:
        return [
            DossierView(d.id, d.title, d.version, d.status, session_title, d.updated_at)
            for d, session_title in repo.list_dossiers(s)
        ]


def list_ideas(fmt: str | None = None) -> list[IdeaView]:
    with session_scope() as s:
        return [
            IdeaView(i.id, i.title, i.logline, i.format, i.creative_status, i.score, n)
            for i, n in repo.list_ideas(s, fmt)
        ]
