"""Unified Knowledge Library search (spec §00 5.5, Milestone 7).

Searches what is actually recorded — sources, claims, evidence, document passages,
dossiers, ideas and projects — with filters by project, research session, type,
claim status and source access status. Results carry their research context so
the user can open them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select

from core.database import session_scope
from core.models import (
    Claim,
    Document,
    DocumentChunk,
    Dossier,
    Evidence,
    Idea,
    Project,
    ResearchSession,
    SessionSource,
    Source,
)
from repositories.search_utils import match_all_terms, snippet, terms_of

KINDS = ("source", "claim", "evidence", "passage", "dossier", "idea", "project")
KIND_LABELS = {"source": "Source", "claim": "Claim", "evidence": "Evidence", "passage": "Document passage",
               "dossier": "Dossier", "idea": "Idea", "project": "Project"}
KIND_PLURALS = {"source": "Sources", "claim": "Claims", "evidence": "Evidence", "passage": "Document passages",
                "dossier": "Dossiers", "idea": "Ideas", "project": "Projects"}
PER_KIND_LIMIT = 50


@dataclass(frozen=True)
class SearchFilters:
    kinds: tuple[str, ...] = KINDS
    project_id: int | None = None
    research_session_id: int | None = None
    claim_statuses: tuple[str, ...] = ()
    access_statuses: tuple[str, ...] = ()


@dataclass(frozen=True)
class SearchHit:
    kind: str
    id: int
    title: str
    snippet: str
    research_session_id: int | None = None
    session_title: str | None = None
    badges: tuple[tuple[str, str], ...] = field(default_factory=tuple)  # (enum-ish key, value) for UI labels
    locator: str | None = None


@dataclass(frozen=True)
class SearchResults:
    query: str
    hits: tuple[SearchHit, ...]
    counts: dict[str, int]
    truncated_kinds: tuple[str, ...]

    def of(self, kind: str) -> list[SearchHit]:
        return [h for h in self.hits if h.kind == kind]


def _session_scope_ids(s, filters: SearchFilters) -> list[int] | None:
    """Session ids allowed by the project/session filters; None means unrestricted."""
    if filters.research_session_id is not None:
        return [filters.research_session_id]
    if filters.project_id is not None:
        return list(s.scalars(select(ResearchSession.id).where(ResearchSession.project_id == filters.project_id)))
    return None


def search(query: str, filters: SearchFilters | None = None) -> SearchResults:
    filters = filters or SearchFilters()
    query = (query or "").strip()
    hits: list[SearchHit] = []
    truncated: list[str] = []
    with session_scope() as s:
        session_ids = _session_scope_ids(s, filters)
        titles = dict(s.execute(select(ResearchSession.id, ResearchSession.title)).all())

        def run(kind, stmt, build):
            rows = s.execute(stmt.limit(PER_KIND_LIMIT + 1)).all()
            if len(rows) > PER_KIND_LIMIT:
                truncated.append(kind)
                rows = rows[:PER_KIND_LIMIT]
            hits.extend(build(r) for r in rows)

        if "source" in filters.kinds:
            stmt = (select(Source, SessionSource.research_session_id)
                    .join(SessionSource, SessionSource.source_id == Source.id))
            cond = match_all_terms([Source.title, Source.author, Source.publisher, Source.doi,
                                    Source.provenance_notes], query)
            if cond is not None:
                stmt = stmt.where(cond)
            if session_ids is not None:
                stmt = stmt.where(SessionSource.research_session_id.in_(session_ids))
            if filters.access_statuses:
                stmt = stmt.where(Source.access_status.in_(filters.access_statuses))
            run("source", stmt.order_by(Source.updated_at.desc()), lambda r: SearchHit(
                "source", r[0].id, r[0].title,
                snippet(" · ".join(x for x in (r[0].author, r[0].publisher, r[0].publication_date) if x), query),
                r[1], titles.get(r[1]),
                (("source_type", r[0].source_type), ("access_status", r[0].access_status))))

        if "claim" in filters.kinds:
            stmt = select(Claim)
            cond = match_all_terms([Claim.claim_text, Claim.confidence_rationale], query)
            if cond is not None:
                stmt = stmt.where(cond)
            if session_ids is not None:
                stmt = stmt.where(Claim.research_session_id.in_(session_ids))
            if filters.claim_statuses:
                stmt = stmt.where(Claim.verification_status.in_(filters.claim_statuses))
            run("claim", stmt.order_by(Claim.updated_at.desc()), lambda r: SearchHit(
                "claim", r[0].id, r[0].claim_text, snippet(r[0].confidence_rationale or "", query),
                r[0].research_session_id, titles.get(r[0].research_session_id),
                (("claim_status", r[0].verification_status), ("confidence", r[0].confidence_level),
                 ("origin", r[0].origin))))

        if "evidence" in filters.kinds:
            stmt = (select(Evidence, Source.title, SessionSource.research_session_id)
                    .join(Source, Source.id == Evidence.source_id)
                    .join(SessionSource, SessionSource.source_id == Source.id))
            cond = match_all_terms([Evidence.excerpt, Evidence.notes, Source.title], query)
            if cond is not None:
                stmt = stmt.where(cond)
            if session_ids is not None:
                stmt = stmt.where(SessionSource.research_session_id.in_(session_ids))
            run("evidence", stmt.order_by(Evidence.created_at.desc()), lambda r: SearchHit(
                "evidence", r[0].id, r[1], snippet(r[0].excerpt, query), r[2], titles.get(r[2]),
                (), f"{r[0].locator_type} {r[0].locator_value}" if r[0].locator_value else None))

        if "passage" in filters.kinds and terms_of(query):  # passages only via search (there are many)
            stmt = (select(DocumentChunk, Document.filename, Source.title, SessionSource.research_session_id)
                    .join(Document, Document.id == DocumentChunk.document_id)
                    .join(Source, Source.id == Document.source_id)
                    .join(SessionSource, SessionSource.source_id == Source.id)
                    .where(match_all_terms([DocumentChunk.text_content], query)))
            if session_ids is not None:
                stmt = stmt.where(SessionSource.research_session_id.in_(session_ids))
            run("passage", stmt.order_by(DocumentChunk.document_id, DocumentChunk.chunk_index), lambda r: SearchHit(
                "passage", r[0].id, f"{r[2]} — {r[1]}", snippet(r[0].text_content, query), r[3], titles.get(r[3]),
                (), (f"page {r[0].page_label or r[0].page_number}" if r[0].page_number else r[0].section_reference)))

        if "dossier" in filters.kinds:
            stmt = select(Dossier)
            cond = match_all_terms([Dossier.title, Dossier.content_markdown, Dossier.change_summary], query)
            if cond is not None:
                stmt = stmt.where(cond)
            if session_ids is not None:
                stmt = stmt.where(Dossier.research_session_id.in_(session_ids))
            run("dossier", stmt.order_by(Dossier.created_at.desc()), lambda r: SearchHit(
                "dossier", r[0].id, f"{r[0].title} (v{r[0].version})",
                snippet(r[0].content_markdown, query) if terms_of(query) else (r[0].change_summary or ""),
                r[0].research_session_id, titles.get(r[0].research_session_id),
                (("dossier_status", r[0].status),)))

        if "idea" in filters.kinds:
            stmt = select(Idea)
            cond = match_all_terms([Idea.title, Idea.logline, Idea.synopsis], query)
            if cond is not None:
                stmt = stmt.where(cond)
            if filters.project_id is not None:
                stmt = stmt.where(Idea.project_id == filters.project_id)
            if filters.research_session_id is not None:
                stmt = stmt.where(Idea.research_session_id == filters.research_session_id)
            run("idea", stmt.order_by(Idea.updated_at.desc()), lambda r: SearchHit(
                "idea", r[0].id, r[0].title, snippet(r[0].logline or r[0].synopsis or "", query),
                r[0].research_session_id, titles.get(r[0].research_session_id), (("format", r[0].format),)))

        if "project" in filters.kinds and filters.research_session_id is None:
            stmt = select(Project)
            cond = match_all_terms([Project.title, Project.description], query)
            if cond is not None:
                stmt = stmt.where(cond)
            if filters.project_id is not None:
                stmt = stmt.where(Project.id == filters.project_id)
            run("project", stmt.order_by(Project.updated_at.desc()), lambda r: SearchHit(
                "project", r[0].id, r[0].title, snippet(r[0].description or "", query), None, None,
                (("project_status", r[0].status), ("format", r[0].project_type))))

    # A source linked to several sessions appears once per session; keep the first.
    seen, unique = set(), []
    for h in hits:
        key = (h.kind, h.id)
        if key not in seen:
            seen.add(key)
            unique.append(h)
    counts = {k: sum(1 for h in unique if h.kind == k) for k in KINDS}
    return SearchResults(query, tuple(unique), counts, tuple(truncated))
