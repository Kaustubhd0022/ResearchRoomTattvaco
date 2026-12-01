"""Reusable UI components (spec §06.5).

Each component has a pure ``*_html`` builder (unit-testable) and, where useful,
a thin Streamlit renderer. All interpolated text is HTML-escaped. Status is
always shown as a text label, never by colour alone. Views flagged
``is_sample`` are stamped automatically.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from html import escape

import streamlit as st

from core.enums import (
    AccessStatus,
    ClaimStatus,
    ClaimType,
    ConfidenceLevel,
    CreativeStatus,
    DiscoveryStatus,
    DossierStatus,
    EpistemicLabel,
    EvidenceRelationship,
    ProductionFormat,
    ProjectStatus,
    ResearchSessionStatus,
    SourceType,
)
from schemas.views import (
    ClaimView,
    DiscoveryView,
    DossierView,
    EvidenceView,
    IdeaView,
    ProjectView,
    SessionView,
    SourceView,
)
from ui.status import EPISTEMIC_DESCRIPTIONS, Badge, badge_for, humanize, label_for

BADGE_KINDS = {"success", "warning", "error", "info", "neutral", "accent"}
SAMPLE_STAMP = "Sample"


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def _date(value) -> str | None:
    return f"{value:%d %b %Y}" if value else None


# --- Primitives ---------------------------------------------------------------


def badge_html(label: str, kind: str = "neutral") -> str:
    kind = kind if kind in BADGE_KINDS else "neutral"
    return f'<span class="rr-badge rr-badge-{kind}">{escape(label)}</span>'


def sample_stamp_html() -> str:
    return f'<span class="rr-sample-stamp">{SAMPLE_STAMP}</span>'


def status_badge(label: str, kind: str = "neutral") -> None:
    _html(badge_html(label, kind))


def stat_card_html(label: str, value: int | str, note: str | None = None) -> str:
    note_html = f'<div class="rr-stat-note">{escape(note)}</div>' if note else ""
    return (
        f'<div class="rr-stat"><div class="rr-stat-label">{escape(label)}</div>'
        f'<div class="rr-stat-value">{escape(str(value))}</div>{note_html}</div>'
    )


def stat_card(label: str, value: int | str, note: str | None = None) -> None:
    _html(stat_card_html(label, value, note))


def card_html(
    title: str,
    body: str | None = None,
    *,
    meta: Sequence[str | None] = (),
    badges: Sequence[Badge] = (),
    footer: Sequence[str | None] = (),
    is_sample: bool = False,
    extra_html: str = "",
) -> str:
    """Generic card. ``extra_html`` must already be escaped markup from a builder."""
    stamp = sample_stamp_html() if is_sample else ""
    badge_row = " ".join(badge_html(label, kind) for label, kind in badges)
    meta_text = " · ".join(escape(m) for m in meta if m)
    footer_text = " · ".join(escape(f) for f in footer if f)
    return (
        f'<div class="rr-card{" rr-card-sample" if is_sample else ""}">'
        f'<div class="rr-card-head"><h4>{escape(title)}</h4>{stamp}</div>'
        + (f'<div class="rr-badges">{badge_row}</div>' if badge_row else "")
        + (f'<div class="rr-meta">{meta_text}</div>' if meta_text else "")
        + (f"<p>{escape(body)}</p>" if body else "")
        + extra_html
        + (f'<div class="rr-card-foot">{footer_text}</div>' if footer_text else "")
        + "</div>"
    )


def panel(title: str, body: str, meta: str | None = None) -> None:
    _html(card_html(title, body, meta=[meta]))


# --- States -------------------------------------------------------------------


def empty_state_html(title: str, message: str, hint: str | None = None) -> str:
    hint_html = f'<div class="rr-hint">{escape(hint)}</div>' if hint else ""
    return f'<div class="rr-empty"><h4>{escape(title)}</h4><p>{escape(message)}</p>{hint_html}</div>'


def empty_state(title: str, message: str, hint: str | None = None) -> None:
    _html(empty_state_html(title, message, hint))


def error_state(title: str, message: str, remedy: str | None = None) -> None:
    text = f"**{title}** — {message}"
    if remedy:
        text += f"\n\n{remedy}"
    st.error(text)


@contextmanager
def loading(label: str = "Loading…") -> Iterator[None]:
    """Loading state for any blocking call (database now; AI and retrieval later)."""
    with st.spinner(label, show_time=False):
        yield


def roadmap_html(milestone: str, summary: str, planned: Sequence[str]) -> str:
    items = "".join(f"<li>{escape(item)}</li>" for item in planned)
    return (
        f'<div class="rr-roadmap">{badge_html("Not yet implemented", "warning")} '
        f'<span class="rr-meta">&nbsp;Planned for {escape(milestone)}</span>'
        f"<p>{escape(summary)}</p>" + (f"<ul>{items}</ul>" if items else "") + "</div>"
    )


def not_yet_implemented(milestone: str, summary: str, planned: Sequence[str] = ()) -> None:
    _html(roadmap_html(milestone, summary, planned))


def unavailable_note(milestone: str, what: str) -> None:
    """Caption next to a disabled control explaining when it becomes available."""
    st.caption(f"🔒 {what} arrives in {milestone}.")


# --- Workflow / progress -------------------------------------------------------

STEP_STATES = {
    "done": ("Done", "success"),
    "current": ("Current", "accent"),
    "upcoming": ("Upcoming", "neutral"),
    "unavailable": ("Not yet available", "neutral"),
}


def workflow_stepper_html(steps: Sequence[tuple[str, str, str | None]]) -> str:
    """Steps as (title, state, note). State is one of STEP_STATES."""
    cells = []
    for i, (title, state, note) in enumerate(steps, start=1):
        label, kind = STEP_STATES.get(state, STEP_STATES["upcoming"])
        note_html = f'<div class="rr-step-note">{escape(note)}</div>' if note else ""
        cells.append(
            f'<li class="rr-step rr-step-{state if state in STEP_STATES else "upcoming"}">'
            f'<div class="rr-step-num">{i:02d}</div>'
            f'<div class="rr-step-title">{escape(title)}</div>'
            f"{badge_html(label, kind)}{note_html}</li>"
        )
    return f'<ol class="rr-steps">{"".join(cells)}</ol>'


def workflow_stepper(steps: Sequence[tuple[str, str, str | None]]) -> None:
    _html(workflow_stepper_html(steps))


def score_meter_html(label: str, score: int | None) -> str:
    """Progress-style indicator for 0–100 editorial scores, with the number as text."""
    if score is None:
        return f'<div class="rr-score"><span class="rr-meta">{escape(label)}: not scored</span></div>'
    pct = max(0, min(100, int(score)))
    return (
        f'<div class="rr-score"><span class="rr-meta">{escape(label)}: {pct}/100</span>'
        f'<div class="rr-score-track" role="img" aria-label="{escape(label)} {pct} out of 100">'
        f'<div class="rr-score-fill" style="width:{pct}%"></div></div></div>'
    )


# --- Knowledge labels -----------------------------------------------------------


def epistemic_legend_html() -> str:
    rows = "".join(
        f'<div class="rr-legend-row">{badge_html(*badge_for(EpistemicLabel, label.value))}'
        f'<span>{escape(EPISTEMIC_DESCRIPTIONS[label])}</span></div>'
        for label in EpistemicLabel
    )
    return f'<div class="rr-legend">{rows}</div>'


def epistemic_legend() -> None:
    _html(epistemic_legend_html())


# --- Sources & citations --------------------------------------------------------

ACCESS_NOTES = {
    "inaccessible": "This source could not be inspected.",
    "removed": "This source has been removed and could not be inspected.",
    "restricted": "Access is restricted; contents may not have been inspected.",
    "access_unknown": "Access has not been checked yet.",
    "discovered": "Discovered only; contents not yet inspected.",
    "metadata_available": "Only metadata was available; full text not inspected.",
}


def citation_block_html(source: SourceView, locator: str | None = None) -> str:
    """Reference built only from recorded fields. Missing fields are omitted, never invented."""
    parts = [
        source.author,
        f"<em>{escape(source.title)}</em>",
        source.publisher,
        source.publication_date,
    ]
    rendered = ". ".join(p if p.startswith("<em>") else escape(p) for p in parts if p) + "."
    where = []
    if locator:
        where.append(escape(locator))
    if source.archive_reference:
        where.append(f"Archive ref. {escape(source.archive_reference)}")
    if source.source_url:
        where.append(f'<span class="rr-url">{escape(source.source_url)}</span>')
    if source.access_date:
        where.append(f"Accessed {escape(_date(source.access_date))}")
    note = ACCESS_NOTES.get(source.access_status)
    return (
        f'<div class="rr-cite">{rendered}'
        + (f'<div class="rr-cite-where">{" · ".join(where)}</div>' if where else "")
        + (f'<div class="rr-cite-note">{escape(note)}</div>' if note else "")
        + "</div>"
    )


def source_card_html(source: SourceView) -> str:
    return card_html(
        source.title,
        badges=[
            badge_for(SourceType, source.source_type),
            badge_for(AccessStatus, source.access_status),
        ],
        footer=[f"{source.evidence_count} evidence record{'s' if source.evidence_count != 1 else ''}"],
        is_sample=source.is_sample,
        extra_html=citation_block_html(source),
    )


# --- Claims & evidence ----------------------------------------------------------


def locator_text(locator_type: str | None, locator_value: str | None) -> str:
    if not locator_value:
        return "No locator recorded"
    return f"{humanize(locator_type)} {locator_value}" if locator_type else locator_value


def evidence_html(ev: EvidenceView) -> str:
    rel = badge_html(*badge_for(EvidenceRelationship, ev.relationship_type)) if ev.relationship_type else ""
    kind = ev.relationship_type or "none"
    return (
        f'<div class="rr-evidence rr-evidence-{escape(kind)}">{rel}'
        f"<blockquote>{escape(ev.excerpt)}</blockquote>"
        f'<div class="rr-meta">{escape(ev.source_title)} · {escape(locator_text(ev.locator_type, ev.locator_value))}</div>'
        "</div>"
    )


def claim_panel_html(claim: ClaimView) -> str:
    rationale = (
        f'<div class="rr-rationale"><span class="rr-meta">Rationale:</span> {escape(claim.confidence_rationale)}</div>'
        if claim.confidence_rationale
        else ""
    )
    evidence = "".join(evidence_html(e) for e in claim.evidence) or (
        '<div class="rr-meta rr-warn-text">No evidence linked. This claim cannot be presented as verified.</div>'
    )
    return card_html(
        claim.claim_text,
        badges=[
            badge_for(ClaimStatus, claim.verification_status),
            badge_for(ConfidenceLevel, claim.confidence_level),
            badge_for(ClaimType, claim.claim_type),
        ],
        meta=[claim.session_title],
        footer=[
            f"{len(claim.evidence)} evidence link{'s' if len(claim.evidence) != 1 else ''}",
            f"{claim.citation_count} citation{'s' if claim.citation_count != 1 else ''}",
        ],
        is_sample=claim.is_sample,
        extra_html=rationale + f'<div class="rr-evidence-list">{evidence}</div>',
    )


def claim_panel(claim: ClaimView) -> None:
    _html(claim_panel_html(claim))


# --- Entity cards ---------------------------------------------------------------


def project_card_html(p: ProjectView) -> str:
    return card_html(
        p.title,
        p.description,
        badges=[badge_for(ProjectStatus, p.status), badge_for(ProductionFormat, p.project_type)],
        footer=[
            f"{p.session_count} research session{'s' if p.session_count != 1 else ''}",
            f"Updated {_date(p.updated_at)}" if p.updated_at else None,
        ],
        is_sample=p.is_sample,
    )


def research_card_html(s: SessionView) -> str:
    return card_html(
        s.title,
        s.research_question,
        badges=[badge_for(ResearchSessionStatus, s.status)],
        meta=[s.geographic_scope, s.historical_period],
        footer=[
            f"{s.claim_count} claim{'s' if s.claim_count != 1 else ''}",
            f"Updated {_date(s.updated_at)}" if s.updated_at else None,
        ],
        is_sample=s.is_sample,
    )


def discovery_card_html(d: DiscoveryView) -> str:
    return card_html(
        d.title,
        d.summary,
        badges=[badge_for(DiscoveryStatus, d.status)] + ([(d.category, "accent")] if d.category else []),
        is_sample=d.is_sample,
        extra_html=(
            '<div class="rr-score-row">'
            + score_meter_html("Relevance", d.relevance_score)
            + score_meter_html("Novelty", d.novelty_score)
            + "</div>"
        ),
    )


def dossier_card_html(d: DossierView) -> str:
    return card_html(
        d.title,
        badges=[badge_for(DossierStatus, d.status), (f"Version {d.version}", "neutral")],
        meta=[d.session_title],
        footer=[f"Updated {_date(d.updated_at)}" if d.updated_at else None],
        is_sample=d.is_sample,
    )


def idea_card_html(i: IdeaView) -> str:
    return card_html(
        i.title,
        i.logline,
        badges=[badge_for(CreativeStatus, i.creative_status), badge_for(ProductionFormat, i.format)],
        footer=[f"Linked to {i.linked_claim_count} research claim{'s' if i.linked_claim_count != 1 else ''}"],
        is_sample=i.is_sample,
        extra_html=score_meter_html("Story opportunity (editorial aid)", i.score),
    )


def render_cards(items: Sequence, builder, columns: int = 1) -> None:
    if columns <= 1:
        for item in items:
            _html(builder(item))
        return
    cols = st.columns(columns, gap="medium")
    for index, item in enumerate(items):
        with cols[index % columns]:
            _html(builder(item))


# --- Research engine (Milestone 4) -------------------------------------------------


def _list_html(items) -> str:
    items = [i for i in (items or []) if i]
    if not items:
        return '<p class="rr-meta">None listed.</p>'
    return "<ul>" + "".join(f"<li>{escape(str(i))}</li>" for i in items) + "</ul>"


PLAN_SECTIONS = [
    ("objectives", "Objectives"),
    ("supporting_questions", "Supporting questions"),
    ("search_themes", "Search themes"),
    ("known_uncertainties", "Known uncertainties"),
    ("sensitivity_notes", "Cultural & ethical considerations"),
    ("suggested_workflow", "Suggested workflow"),
]


def plan_html(plan: dict) -> str:
    parts = [f'<div class="rr-plan"><div class="rr-plan-q">{escape(plan.get("main_question", ""))}</div>']
    for key, label in PLAN_SECTIONS[:3]:
        parts.append(f"<h5>{label}</h5>{_list_html(plan.get(key))}")
    priorities = plan.get("source_priorities") or []
    parts.append("<h5>Source priorities</h5>")
    if priorities:
        parts.append("<ul>" + "".join(
            f"<li><strong>{escape(p.get('source_category', ''))}</strong> — {escape(p.get('rationale', ''))}</li>"
            for p in priorities) + "</ul>")
    else:
        parts.append('<p class="rr-meta">None listed.</p>')
    for key, label in PLAN_SECTIONS[3:]:
        parts.append(f"<h5>{label}</h5>{_list_html(plan.get(key))}")
    parts.append("</div>")
    return "".join(parts)


def search_result_html(c, *, registered: bool = False) -> str:
    """Card for a provider search result (a discovery lead, not evidence)."""
    badges = [("Search result · metadata only", "neutral")]
    if c.is_retracted:
        badges.insert(0, ("Retracted", "error"))
    if registered:
        badges.append(("Added to this research", "success"))
    if c.is_open_access:
        badges.append(("Open access", "info"))
    meta = [
        ", ".join(c.authors[:4]) + (" et al." if len(c.authors) > 4 else "") if c.authors else None,
        str(c.publication_year) if c.publication_year else None,
        c.venue,
        c.work_type,
    ]
    footer = [
        f"DOI {c.doi}" if c.doi else None,
        f"Cited by {c.cited_by_count}" if c.cited_by_count is not None else None,
        f"{c.provider} {c.external_id}",
    ]
    abstract = (
        f'<div class="rr-abstract"><span class="rr-meta">Abstract preview (from provider):</span> '
        f"{escape(c.abstract_preview)}</div>"
        if c.abstract_preview else '<div class="rr-meta">No abstract available from provider.</div>'
    )
    return card_html(c.title, meta=meta, badges=badges, footer=footer, extra_html=abstract)


def session_source_html(v) -> str:
    badges = [badge_for(AccessStatus, v.access_status)]
    if v.provenance_notes and "RETRACTED" in v.provenance_notes:
        badges.insert(0, ("Retracted", "error"))
    meta = [v.author[:160] + ("…" if v.author and len(v.author) > 160 else "") if v.author else None,
            v.publication_date, v.publisher]
    footer = [f"Found via “{v.discovery_query}”" if v.discovery_query else None,
              f"DOI {v.doi}" if v.doi else None,
              f"Added {_date(v.added_at)}"]
    link = (f'<div class="rr-cite-where"><span class="rr-url">{escape(v.source_url)}</span></div>'
            if v.source_url else "")
    return card_html(v.title, meta=meta, badges=badges, footer=footer, extra_html=link)


# --- Evidence Centre (Milestone 5) -------------------------------------------------

AI_ASSESSMENT_BADGES = {
    "supports": ("AI check: supports", "success"),
    "partially_supports": ("AI check: partially supports", "info"),
    "contradicts": ("AI check: contradicts", "error"),
    "insufficient": ("AI check: insufficient", "warning"),
}


def evidence_item_html(e) -> str:
    badges = [badge_for(AccessStatus, e.source_access_status)]
    if e.source_retracted:
        badges.insert(0, ("Retracted source", "error"))
    if getattr(e, "document_chunk_id", None):
        badges.append(("From uploaded document", "info"))
    loc = locator_text(e.locator_type, e.locator_value)
    return card_html(
        f"{e.source_title}",
        badges=badges,
        footer=[loc, e.evidence_type, f"Recorded {_date(e.created_at)}"],
        extra_html=f'<div class="rr-evidence"><blockquote>{escape(e.excerpt)}</blockquote>'
                   + (f'<div class="rr-meta">Note: {escape(e.notes)}</div>' if e.notes else "") + "</div>",
    )


def link_html(link) -> str:
    ev = link.evidence
    rel = badge_html(*badge_for(EvidenceRelationship, link.relationship))
    ai = ""
    if link.ai_assessment:
        a = link.ai_assessment
        label, kind = AI_ASSESSMENT_BADGES.get(a.get("assessment"), ("AI check", "neutral"))
        ai = (f'<div class="rr-meta" style="margin-top:0.35rem">{badge_html(label, kind)} '
              f'{escape(a.get("rationale", ""))}'
              + (f' <em>Missing: {escape(a["missing_context"])}</em>' if a.get("missing_context") else "")
              + f' <span class="rr-meta">({escape(a.get("model", ""))}, advisory only)</span></div>')
    retracted = badge_html("Retracted source", "error") + " " if ev.source_retracted else ""
    return (
        f'<div class="rr-evidence rr-evidence-{escape(link.relationship)}">{retracted}{rel}'
        f"<blockquote>{escape(ev.excerpt)}</blockquote>"
        f'<div class="rr-meta">{escape(ev.source_title)} · '
        f'{escape(locator_text(ev.locator_type, ev.locator_value) or "no locator")} · source '
        f'{escape(ev.source_access_status.replace("_", " "))}</div>'
        + (f'<div class="rr-meta">Reviewer note: {escape(link.reviewer_notes)}</div>' if link.reviewer_notes else "")
        + ai + "</div>"
    )


def claim_detail_html(c) -> str:
    badges = [badge_for(ClaimStatus, c.verification_status), badge_for(ConfidenceLevel, c.confidence_level),
              badge_for(ClaimType, c.claim_type)]
    if c.origin == "ai_extracted":
        badges.append(("AI-extracted", "accent"))
    rationale = (f'<div class="rr-rationale"><span class="rr-meta">Rationale:</span> '
                 f"{escape(c.confidence_rationale)}</div>" if c.confidence_rationale else "")
    links = "".join(link_html(l) for l in c.links) or (
        '<div class="rr-meta rr-warn-text">No evidence linked. This claim cannot be presented as verified.</div>')
    cites = "".join(f'<div class="rr-cite">{escape(ct.citation_text)}</div>' for ct in c.citations)
    return card_html(
        c.claim_text, badges=badges,
        footer=[f"{len(c.links)} evidence link{'s' if len(c.links) != 1 else ''}",
                f"{len(c.citations)} citation{'s' if len(c.citations) != 1 else ''}"],
        extra_html=rationale + f'<div class="rr-evidence-list">{links}</div>' + cites,
    )


AUDIT_SEVERITY = {"critical": ("Critical", "error"), "warning": ("Warning", "warning"), "info": ("Note", "info")}


def audit_issue_html(issue) -> str:
    label, kind = AUDIT_SEVERITY.get(issue.severity, ("Note", "neutral"))
    return (f'<div class="rr-card" style="padding:0.7rem 1rem">{badge_html(label, kind)} '
            f'<span>{escape(issue.message)}</span>'
            f'<div class="rr-meta" style="margin-top:0.3rem">Claim: {escape(issue.claim_text[:160])}</div></div>')


# --- Documents (Milestone 6) -------------------------------------------------------

DOC_STATUS = {"completed": ("Text extracted", "success"), "failed": ("Extraction failed", "error"),
              "processing": ("Processing", "warning"), "pending": ("Pending", "neutral")}


def document_html(d) -> str:
    if not d.size_bytes:
        size = None
    elif d.size_bytes < 1024 * 1024:
        size = f"{max(1, round(d.size_bytes / 1024))} KB"
    else:
        size = f"{d.size_bytes / 1024 / 1024:.1f} MB"
    pages = f"{d.page_count} pages" if d.page_count else None
    footer = [d.kind, pages, f"{d.chunk_count} passages", size, f"Uploaded {_date(d.created_at)}"]
    extra = f'<div class="rr-cite-note">{escape(d.error)}</div>' if d.error else ""
    return card_html(d.filename, badges=[DOC_STATUS.get(d.status, (d.status, "neutral"))],
                     meta=[f"Source: {d.source_title}"], footer=footer, extra_html=extra)


def passage_html(c, highlight: str | None = None) -> str:
    loc_type, loc_value = c.locator
    label = f"Page {loc_value}" if loc_type == "page" else loc_value
    body = highlight_html(c.text, highlight)
    return (f'<div class="rr-card" style="padding:0.8rem 1rem">{badge_html(label, "accent")} '
            f'<span class="rr-meta">passage {c.chunk_index + 1}</span>'
            f'<div class="rr-passage">{body}</div></div>')


def highlight_html(text: str, query: str | None) -> str:
    """Escape text and wrap query terms in <mark>. Matching runs on raw text, so entities stay intact."""
    terms = sorted({t for t in (query or "").split() if len(t) > 1}, key=len, reverse=True)[:8]
    if not terms:
        return escape(text).replace("\n\n", "<br/><br/>")
    pattern = re.compile("|".join(re.escape(t) for t in terms), re.IGNORECASE)
    out, pos = [], 0
    for m in pattern.finditer(text):
        out.append(escape(text[pos:m.start()]))
        out.append(f"<mark>{escape(m.group(0))}</mark>")
        pos = m.end()
    out.append(escape(text[pos:]))
    return "".join(out).replace("\n\n", "<br/><br/>")


# --- Creative intelligence (Milestone 8) ---------------------------------------------

ELEMENT_GROUPS = (
    ("verified_fact", "Grounded in verified research"),
    ("supported_interpretation", "Interpretations of verified research"),
    ("unverified_claim", "Not established — disputed or unverified"),
    ("creative_hypothesis", "Creative hypotheses"),
    ("fictional_invention", "Fictional inventions"),
)
SUITABILITY = {"high": ("High", "success"), "medium": ("Medium", "info"), "low": ("Low", "neutral")}


def concept_html(idea) -> str:
    badges = [badge_for(CreativeStatus, idea.creative_status), badge_for(ProductionFormat, idea.format)]
    if idea.is_ai_generated:
        badges.insert(0, ("AI-generated concept", "accent"))
    groups = []
    for label, heading in ELEMENT_GROUPS:
        items = [e for e in idea.elements if e.effective_label == label]
        if not items:
            continue
        rows = []
        for e in items:
            claims = "".join(
                f'<div class="rr-meta">↳ claim {c.id} · {escape(c.status.replace("_", " "))}: {escape(c.text[:140])}</div>'
                for c in e.claims)
            problem = (f'<div class="rr-cite-note">Labelled “{escape(e.ai_label.replace("_", " "))}” by the AI; '
                       f'shown as {escape(e.effective_label.replace("_", " "))}. {escape(e.problem)}</div>'
                       if e.problem else "")
            rows.append(f'<li>{escape(e.text)}{claims}{problem}</li>')
        groups.append(f'<div class="rr-element-group">{badge_html(*badge_for(EpistemicLabel, label))} '
                      f'<span class="rr-meta">{escape(heading)}</span><ul>{"".join(rows)}</ul></div>')
    warn = "".join(f'<div class="rr-cite-note">⚠ {escape(w)}</div>' for w in idea.integrity_warnings)
    fits = " ".join(
        badge_html(f'{label_for(ProductionFormat, f["format"])}: {SUITABILITY.get(f["suitability"], (f["suitability"], ""))[0]}',
                   SUITABILITY.get(f["suitability"], ("", "neutral"))[1])
        for f in idea.format_suitability)
    sens = ("<div class=\"rr-meta\" style=\"margin-top:0.5rem\"><strong>Sensitivity:</strong> "
            + escape(" · ".join(idea.sensitivity_notes)) + "</div>") if idea.sensitivity_notes else ""
    score = score_meter_html(f"Story opportunity — {idea.band} (editorial aid, not a commercial prediction)", idea.score)
    return card_html(
        idea.title, idea.synopsis, badges=badges, meta=[idea.logline],
        footer=[f"{idea.model} · {idea.prompt}" if idea.model else None,
                f"Note: {idea.editorial_note}" if idea.editorial_note else None],
        extra_html=score + f'<div class="rr-badges" style="margin-top:0.6rem">{fits}</div>' + warn
                   + "".join(groups) + sens,
    )
