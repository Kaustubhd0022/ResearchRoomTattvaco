"""Projects: creation, organisation of research sessions, status."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select

from core.database import session_scope
from core.enums import ProjectStatus
from core.models import Dossier, Idea, Project, ResearchSession
from core.access import requires
from repositories import audit_repository as audit
from schemas.research import ProjectInput
from services.research_service import NotFoundError


@requires("projects.write")
def create_project(data: ProjectInput) -> int:
    with session_scope() as s:
        project = Project(title=data.title, description=data.description,
                          project_type=data.project_type.value)
        s.add(project)
        s.flush()
        audit.record(s, "project.created", "project", project.id,
                     {"title": project.title, "project_type": project.project_type})
        return project.id


def project_choices() -> list[tuple[int, str]]:
    with session_scope() as s:
        return [(p.id, p.title) for p in s.query(Project).filter(Project.status == "active")
                .order_by(Project.title).all()]


# --- Organisation (Milestone 7) -----------------------------------------------------

@dataclass(frozen=True)
class ProjectSessionItem:
    id: int
    title: str
    status: str
    dossier_versions: int
    updated_at: datetime


@dataclass(frozen=True)
class ProjectDetail:
    id: int
    title: str
    description: str | None
    project_type: str
    status: str
    sessions: tuple[ProjectSessionItem, ...]
    idea_count: int
    created_at: datetime


def project_detail(project_id: int) -> ProjectDetail:
    with session_scope() as s:
        p = s.get(Project, project_id)
        if p is None:
            raise NotFoundError(f"Project {project_id} not found")
        dossier_counts = (select(Dossier.research_session_id, func.count().label("n"))
                          .group_by(Dossier.research_session_id).subquery())
        rows = s.execute(
            select(ResearchSession, func.coalesce(dossier_counts.c.n, 0))
            .outerjoin(dossier_counts, dossier_counts.c.research_session_id == ResearchSession.id)
            .where(ResearchSession.project_id == project_id)
            .order_by(ResearchSession.updated_at.desc())
        ).all()
        ideas = s.scalar(select(func.count()).select_from(Idea).where(Idea.project_id == project_id)) or 0
        return ProjectDetail(p.id, p.title, p.description, p.project_type, p.status,
                             tuple(ProjectSessionItem(r.id, r.title, r.status, n, r.updated_at) for r, n in rows),
                             ideas, p.created_at)


def all_projects() -> list[tuple[int, str, str]]:
    with session_scope() as s:
        return [(p.id, p.title, p.status) for p in s.query(Project).order_by(Project.title)]


@requires("projects.write")
def assign_session(research_session_id: int, project_id: int | None) -> None:
    """Move a research session into a project (or out of any project with ``None``)."""
    with session_scope() as s:
        rs = s.get(ResearchSession, research_session_id)
        if rs is None:
            raise NotFoundError(f"Research session {research_session_id} not found")
        if project_id is not None and s.get(Project, project_id) is None:
            raise NotFoundError(f"Project {project_id} not found")
        if rs.project_id == project_id:
            return
        before = rs.project_id
        rs.project_id = project_id
        audit.record(s, "research_session.project_changed", "research_session", rs.id,
                     {"before": before, "after": project_id})


@requires("projects.status")
def set_project_status(project_id: int, status: ProjectStatus) -> None:
    with session_scope() as s:
        p = s.get(Project, project_id)
        if p is None:
            raise NotFoundError(f"Project {project_id} not found")
        if p.status == status.value:
            return
        before = p.status
        p.status = status.value
        audit.record(s, "project.status_changed", "project", p.id, {"before": before, "after": status.value})
