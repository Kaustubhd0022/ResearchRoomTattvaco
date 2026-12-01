"""Citation text built only from recorded source metadata (spec §05.10).

Nothing is invented: missing fields are omitted, never guessed.
"""

from __future__ import annotations

from core.models import Evidence, Source

CITATION_STYLE = "research-room-basic-v1"


def locator_text(locator_type: str | None, locator_value: str | None) -> str | None:
    if not locator_value:
        return None
    labels = {"page": "p.", "section": "§", "paragraph": "para.", "timestamp": "at",
              "archival_reference": "archive ref.", "url_fragment": "at", "other": ""}
    prefix = labels.get(locator_type or "", "")
    return f"{prefix} {locator_value}".strip()


def format_citation(source: Source, locator: str | None = None) -> str:
    parts = [source.author, source.title, source.publisher, source.publication_date]
    text = ". ".join(p.strip().rstrip(".") for p in parts if p and p.strip())
    tail = []
    if locator:
        tail.append(locator)
    if source.archive_reference:
        tail.append(f"Archive reference {source.archive_reference}")
    if source.doi:
        tail.append(f"https://doi.org/{source.doi}")
    elif source.source_url:
        tail.append(source.source_url)
    if source.access_date:
        tail.append(f"Accessed {source.access_date:%d %B %Y}")
    return text + ("." if text else "") + ("".join(f" {t}." for t in tail))


def citation_for_evidence(source: Source, evidence: Evidence) -> tuple[str | None, str]:
    loc = locator_text(evidence.locator_type, evidence.locator_value)
    return loc, format_citation(source, loc)
