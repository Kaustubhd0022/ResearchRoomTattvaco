"""Portable, injection-safe keyword matching for SQLite and PostgreSQL.

Every term must match (AND); a term may match any of the given columns (OR).
LIKE wildcards in user input are escaped; values are bound parameters.
"""

from __future__ import annotations

from sqlalchemy import and_, or_

MAX_TERMS = 8
ESCAPE = "\\"


def terms_of(query: str | None) -> list[str]:
    return [t for t in (query or "").split() if t][:MAX_TERMS]


def like_pattern(term: str) -> str:
    escaped = term.replace(ESCAPE, ESCAPE * 2).replace("%", ESCAPE + "%").replace("_", ESCAPE + "_")
    return f"%{escaped}%"


def match_all_terms(columns, query: str | None):
    """SQL condition: every term appears in at least one of ``columns``. None when no terms."""
    terms = terms_of(query)
    if not terms:
        return None
    return and_(*[or_(*[col.ilike(like_pattern(t), escape=ESCAPE) for col in columns]) for t in terms])


def snippet(text: str | None, query: str | None, width: int = 220) -> str:
    """A window of ``text`` around the first matching term (plain text; escape when rendering)."""
    if not text:
        return ""
    flat = " ".join(text.split())
    lower = flat.lower()
    positions = [lower.find(t.lower()) for t in terms_of(query)]
    positions = [p for p in positions if p >= 0]
    if not positions or len(flat) <= width:
        return flat[:width] + ("…" if len(flat) > width else "")
    start = max(0, min(positions) - width // 3)
    end = min(len(flat), start + width)
    return ("…" if start > 0 else "") + flat[start:end] + ("…" if end < len(flat) else "")
