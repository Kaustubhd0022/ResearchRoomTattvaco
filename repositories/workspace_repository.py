"""Read-only aggregate counts for the workspace dashboard."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.enums import ACTIVE_SESSION_STATUSES, ClaimStatus, DiscoveryStatus, ProjectStatus
from core.models import Claim, DiscoveryItem, Dossier, Project, ResearchSession


def count_active_projects(session: Session) -> int:
    stmt = select(func.count()).select_from(Project).where(Project.status == ProjectStatus.ACTIVE)
    return session.scalar(stmt) or 0


def count_active_research_sessions(session: Session) -> int:
    stmt = (
        select(func.count())
        .select_from(ResearchSession)
        .where(ResearchSession.status.in_([s.value for s in ACTIVE_SESSION_STATUSES]))
    )
    return session.scalar(stmt) or 0


def count_claims_pending_review(session: Session) -> int:
    stmt = (
        select(func.count())
        .select_from(Claim)
        .where(Claim.verification_status == ClaimStatus.PENDING_REVIEW)
    )
    return session.scalar(stmt) or 0


def count_dossiers(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Dossier)) or 0


def count_discoveries_awaiting_review(session: Session) -> int:
    stmt = (
        select(func.count())
        .select_from(DiscoveryItem)
        .where(
            DiscoveryItem.status.in_([DiscoveryStatus.CANDIDATE, DiscoveryStatus.UNDER_REVIEW])
        )
    )
    return session.scalar(stmt) or 0
