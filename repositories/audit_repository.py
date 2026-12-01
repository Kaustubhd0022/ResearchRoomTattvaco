"""Audit trail writes (spec §10.4). Called inside the same transaction as the change."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from core.access import current_actor
from core.models import AuditLog


def record(
    session: Session,
    action: str,
    entity_type: str,
    entity_id: int | None,
    details: dict[str, Any] | None = None,
    actor_id: int | None = None,
) -> None:
    if actor_id is None:
        actor = current_actor()
        actor_id = actor.user_id if actor else None
    session.add(AuditLog(action=action, entity_type=entity_type, entity_id=entity_id,
                         details=details or {}, actor_id=actor_id))
