"""Persistence for AI usage logs."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.enums import AIRunStatus
from core.models import AIUsageLog


def add(session: Session, entry: AIUsageLog) -> AIUsageLog:
    session.add(entry)
    session.flush()
    return entry


def summary(session: Session) -> dict:
    row = session.execute(
        select(
            func.count(AIUsageLog.id),
            func.count(AIUsageLog.id).filter(AIUsageLog.status == AIRunStatus.SUCCEEDED),
            func.coalesce(func.sum(AIUsageLog.input_tokens), 0),
            func.coalesce(func.sum(AIUsageLog.output_tokens), 0),
            func.sum(AIUsageLog.cost_usd),
            func.count(AIUsageLog.id).filter(
                AIUsageLog.cost_usd.is_(None), AIUsageLog.status == AIRunStatus.SUCCEEDED
            ),
        )
    ).one()
    return {
        "calls": row[0],
        "succeeded": row[1],
        "input_tokens": row[2],
        "output_tokens": row[3],
        "cost_usd": row[4],
        "unpriced_calls": row[5],
    }


def recent(session: Session, limit: int = 20) -> Sequence[AIUsageLog]:
    stmt = select(AIUsageLog).order_by(AIUsageLog.created_at.desc(), AIUsageLog.id.desc()).limit(limit)
    return session.scalars(stmt).all()


def usage_since(session: Session, since) -> tuple[int, float]:
    """(tokens, cost_usd) for calls since ``since`` (tokens counted whenever recorded)."""
    row = session.execute(
        select(func.coalesce(func.sum(AIUsageLog.total_tokens), 0), func.coalesce(func.sum(AIUsageLog.cost_usd), 0.0))
        .where(AIUsageLog.created_at >= since)
    ).one()
    return int(row[0]), float(row[1])
