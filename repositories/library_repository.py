"""Read-only listing queries used across the workspace pages.

Write operations arrive with the milestones that own each entity.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from core.enums import ClaimStatus, EvidenceRelationship
from core.models import (
    Citation,
    Claim,
    ClaimEvidence,
    DiscoveryItem,
    Dossier,
    Evidence,
    Idea,
    IdeaClaim,
    Project,
    ResearchSession,
    Source,
)

DEFAULT_LIMIT = 50


def count_rows(session: Session, model) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def _count_subquery(fk_column, label: str):
    return (
        select(fk_column, func.count().label(label)).group_by(fk_column).subquery()
    )


def list_projects(session: Session, limit: int = DEFAULT_LIMIT):
    counts = _count_subquery(ResearchSession.project_id, "n")
    stmt = (
        select(Project, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.project_id == Project.id)
        .order_by(Project.updated_at.desc())
        .limit(limit)
    )
    return session.execute(stmt).all()


def list_sessions(session: Session, limit: int = DEFAULT_LIMIT):
    counts = _count_subquery(Claim.research_session_id, "n")
    stmt = (
        select(ResearchSession, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.research_session_id == ResearchSession.id)
        .order_by(ResearchSession.updated_at.desc())
        .limit(limit)
    )
    return session.execute(stmt).all()


def list_discoveries(
    session: Session,
    categories: Iterable[str] | None = None,
    statuses: Iterable[str] | None = None,
    limit: int = DEFAULT_LIMIT,
) -> Sequence[DiscoveryItem]:
    stmt: Select = select(DiscoveryItem).order_by(DiscoveryItem.created_at.desc()).limit(limit)
    if categories:
        stmt = stmt.where(DiscoveryItem.category.in_(list(categories)))
    if statuses:
        stmt = stmt.where(DiscoveryItem.status.in_(list(statuses)))
    return session.scalars(stmt).all()


def discovery_categories(session: Session) -> list[str]:
    stmt = (
        select(DiscoveryItem.category)
        .where(DiscoveryItem.category.is_not(None))
        .distinct()
        .order_by(DiscoveryItem.category)
    )
    return list(session.scalars(stmt).all())


def list_sources(session: Session, limit: int = DEFAULT_LIMIT):
    counts = _count_subquery(Evidence.source_id, "n")
    stmt = (
        select(Source, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.source_id == Source.id)
        .order_by(Source.updated_at.desc())
        .limit(limit)
    )
    return session.execute(stmt).all()


def _claims_stmt(limit: int) -> Select:
    citations = _count_subquery(Citation.claim_id, "n")
    return (
        select(Claim, ResearchSession.title, func.coalesce(citations.c.n, 0))
        .join(ResearchSession, ResearchSession.id == Claim.research_session_id)
        .outerjoin(citations, citations.c.claim_id == Claim.id)
        .order_by(Claim.updated_at.desc())
        .limit(limit)
    )


def list_claims(
    session: Session, statuses: Iterable[str] | None = None, limit: int = DEFAULT_LIMIT
):
    stmt = _claims_stmt(limit)
    if statuses:
        stmt = stmt.where(Claim.verification_status.in_(list(statuses)))
    return session.execute(stmt).all()


def list_contradiction_claims(session: Session, limit: int = DEFAULT_LIMIT):
    """Claims that are disputed/contradicted, or have any contradicting evidence."""
    contradicted_ids = select(ClaimEvidence.claim_id).where(
        ClaimEvidence.relationship_type == EvidenceRelationship.CONTRADICTS
    )
    stmt = _claims_stmt(limit).where(
        or_(
            Claim.verification_status.in_([ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED]),
            Claim.id.in_(contradicted_ids),
        )
    )
    return session.execute(stmt).all()


def evidence_for_claims(session: Session, claim_ids: Sequence[int]):
    if not claim_ids:
        return []
    stmt = (
        select(ClaimEvidence.claim_id, ClaimEvidence.relationship_type, Evidence, Source.title)
        .join(Evidence, Evidence.id == ClaimEvidence.evidence_id)
        .join(Source, Source.id == Evidence.source_id)
        .where(ClaimEvidence.claim_id.in_(claim_ids))
        .order_by(ClaimEvidence.claim_id, ClaimEvidence.id)
    )
    return session.execute(stmt).all()


def list_dossiers(session: Session, limit: int = DEFAULT_LIMIT):
    stmt = (
        select(Dossier, ResearchSession.title)
        .join(ResearchSession, ResearchSession.id == Dossier.research_session_id)
        .order_by(Dossier.updated_at.desc())
        .limit(limit)
    )
    return session.execute(stmt).all()


def list_ideas(session: Session, fmt: str | None = None, limit: int = DEFAULT_LIMIT):
    counts = _count_subquery(IdeaClaim.idea_id, "n")
    stmt = (
        select(Idea, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.idea_id == Idea.id)
        .order_by(Idea.updated_at.desc())
        .limit(limit)
    )
    if fmt:
        stmt = stmt.where(Idea.format == fmt)
    return session.execute(stmt).all()
