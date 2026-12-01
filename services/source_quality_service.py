"""Source dependencies (spec §05.8) and editorial source-quality assessments (spec §05.7).

Dependencies record that one source derives from, repeats, or shares an original
with another, so the audit can tell independent corroboration from repetition.

Quality scores use the spec's illustrative weights (authority 25, methodology 25,
relevance 20, corroboration 20, context 10). They are editorial aids with a
written rationale — not probabilities of truth, and kept separate from claim
confidence.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import or_, select

from core.database import session_scope
from core.enums import SourceDependencyType
from core.models import SessionSource, Source, SourceDependency, SourceQualityAssessment
from core.access import requires
from repositories import audit_repository as audit
from services.evidence_service import RuleViolation
from services.research_service import NotFoundError

QUALITY_DIMENSIONS = (
    ("authority", "Authority and provenance", 25),
    ("methodology", "Evidence and methodology", 25),
    ("relevance", "Relevance", 20),
    ("corroboration", "Independent corroboration", 20),
    ("context", "Date and context", 10),
)


class DependencyInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    source_id: int
    depends_on_source_id: int
    dependency_type: SourceDependencyType
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def not_self(self):
        if self.source_id == self.depends_on_source_id:
            raise ValueError("A source cannot depend on itself")
        return self


class QualityInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    source_id: int
    research_session_id: int | None = None
    authority: int = Field(ge=0, le=25)
    methodology: int = Field(ge=0, le=25)
    relevance: int = Field(ge=0, le=20)
    corroboration: int = Field(ge=0, le=20)
    context: int = Field(ge=0, le=10)
    rationale: str = Field(min_length=10, max_length=4000)


@dataclass(frozen=True)
class DependencyItem:
    id: int
    source_id: int
    source_title: str
    depends_on_source_id: int
    depends_on_title: str
    dependency_type: str
    notes: str | None


@dataclass(frozen=True)
class QualityItem:
    id: int
    source_id: int
    scores: dict[str, int]
    total: int
    rationale: str
    created_at: datetime


@requires("research.write")
def add_dependency(data: DependencyInput) -> int:
    with session_scope() as s:
        for sid in (data.source_id, data.depends_on_source_id):
            if s.get(Source, sid) is None:
                raise NotFoundError(f"Source {sid} not found")
        existing = s.scalars(select(SourceDependency).where(
            or_((SourceDependency.source_id == data.source_id)
                & (SourceDependency.depends_on_source_id == data.depends_on_source_id),
                (SourceDependency.source_id == data.depends_on_source_id)
                & (SourceDependency.depends_on_source_id == data.source_id)))).first()
        if existing is not None:
            raise RuleViolation("A dependency between these two sources is already recorded.")
        dep = SourceDependency(source_id=data.source_id, depends_on_source_id=data.depends_on_source_id,
                               dependency_type=data.dependency_type.value, notes=data.notes)
        s.add(dep)
        s.flush()
        audit.record(s, "source.dependency_added", "source", data.source_id,
                     {"depends_on": data.depends_on_source_id, "type": data.dependency_type.value,
                      "notes": data.notes})
        return dep.id


@requires("research.write")
def remove_dependency(dependency_id: int, reason: str) -> None:
    if not reason or len(reason.strip()) < 3:
        raise RuleViolation("Give a reason for removing the dependency.")
    with session_scope() as s:
        dep = s.get(SourceDependency, dependency_id)
        if dep is None:
            raise NotFoundError(f"Dependency {dependency_id} not found")
        audit.record(s, "source.dependency_removed", "source", dep.source_id,
                     {"depends_on": dep.depends_on_source_id, "type": dep.dependency_type, "reason": reason})
        s.delete(dep)


def session_dependencies(research_session_id: int) -> list[DependencyItem]:
    with session_scope() as s:
        ids = set(s.scalars(select(SessionSource.source_id)
                            .where(SessionSource.research_session_id == research_session_id)))
        if not ids:
            return []
        titles = dict(s.execute(select(Source.id, Source.title).where(Source.id.in_(ids))).all())
        deps = s.scalars(select(SourceDependency).where(
            SourceDependency.source_id.in_(ids) | SourceDependency.depends_on_source_id.in_(ids)))
        out = []
        for d in deps:
            for sid in (d.source_id, d.depends_on_source_id):
                if sid not in titles:
                    titles[sid] = s.get(Source, sid).title
            out.append(DependencyItem(d.id, d.source_id, titles[d.source_id], d.depends_on_source_id,
                                      titles[d.depends_on_source_id], d.dependency_type, d.notes))
        return out


def origin_groups(source_ids: set[int]) -> list[set[int]]:
    """Partition sources into groups sharing an origin (any recorded dependency, transitively)."""
    if not source_ids:
        return []
    parent = {sid: sid for sid in source_ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    with session_scope() as s:
        pairs = s.execute(select(SourceDependency.source_id, SourceDependency.depends_on_source_id)).all()
    # Include intermediates so A→X←B links A and B even if X is not among ``source_ids``.
    for a, b in pairs:
        parent.setdefault(a, a)
        parent.setdefault(b, b)
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    groups: dict[int, set[int]] = defaultdict(set)
    for sid in source_ids:
        groups[find(sid)].add(sid)
    return list(groups.values())


@requires("research.write")
def assess_quality(data: QualityInput) -> QualityItem:
    with session_scope() as s:
        if s.get(Source, data.source_id) is None:
            raise NotFoundError(f"Source {data.source_id} not found")
        qa = SourceQualityAssessment(**data.model_dump())
        s.add(qa)
        s.flush()
        audit.record(s, "source.quality_assessed", "source", data.source_id,
                     {"total": qa.total, "scores": {k: getattr(qa, k) for k, _, _ in QUALITY_DIMENSIONS},
                      "rationale": data.rationale})
        return _quality_item(qa)


def _quality_item(qa: SourceQualityAssessment) -> QualityItem:
    scores = {k: getattr(qa, k) for k, _, _ in QUALITY_DIMENSIONS}
    return QualityItem(qa.id, qa.source_id, scores, qa.total, qa.rationale, qa.created_at)


def latest_quality(source_ids: list[int]) -> dict[int, QualityItem]:
    """Most recent assessment per source."""
    if not source_ids:
        return {}
    with session_scope() as s:
        rows = s.scalars(select(SourceQualityAssessment)
                         .where(SourceQualityAssessment.source_id.in_(source_ids))
                         .order_by(SourceQualityAssessment.created_at, SourceQualityAssessment.id))
        out: dict[int, QualityItem] = {}
        for qa in rows:
            out[qa.source_id] = _quality_item(qa)  # later rows overwrite earlier ones
        return out
