"""Knowledge Library — search and browse everything recorded (spec §00 5.5, Milestone 7)."""

import streamlit as st

from core.enums import AccessStatus, ClaimStatus, ConfidenceLevel, DossierStatus, ProductionFormat, ProjectStatus, SourceType
from services import dossier_service, library_service, project_service, research_service
from services.library_search_service import KIND_LABELS, KIND_PLURALS, KINDS, SearchFilters, search
from ui import demo
from ui.components import (
    badge_html,
    card_html,
    dossier_card_html,
    empty_state,
    highlight_html,
    render_cards,
    stat_card,
)
from ui.guards import load, require_database
from ui.layout import page_header, section_heading
from ui.status import badge_for, label_for

BADGE_ENUMS = {"source_type": SourceType, "access_status": AccessStatus, "claim_status": ClaimStatus,
               "confidence": ConfidenceLevel, "dossier_status": DossierStatus, "format": ProductionFormat,
               "project_status": ProjectStatus}


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def hit_html(hit, query: str) -> str:
    badges = [badge_for(BADGE_ENUMS[k], v) for k, v in hit.badges if k in BADGE_ENUMS]
    if ("origin", "ai_extracted") in hit.badges:
        badges.append(("AI-extracted", "accent"))
    title_html = highlight_html(hit.title[:300], query)
    snippet_html = f'<p>{highlight_html(hit.snippet, query)}</p>' if hit.snippet else ""
    meta = " · ".join(x for x in [
        f"Research: {hit.session_title}" if hit.session_title else None, hit.locator] if x)
    badge_row = " ".join(badge_html(l, k) for l, k in badges)
    return (f'<div class="rr-card"><div class="rr-card-head"><h4>{title_html}</h4>'
            f'{badge_html(KIND_LABELS[hit.kind], "neutral")}</div>'
            + (f'<div class="rr-badges">{badge_row}</div>' if badge_row else "")
            + (f'<div class="rr-meta">{highlight_html(meta, "")}</div>' if meta else "")
            + snippet_html + "</div>")


page_header(
    "Knowledge Library",
    "Search and browse everything recorded: sources, claims, evidence, document passages, dossiers, "
    "ideas and projects.",
    eyebrow="Knowledge",
)
require_database()

counts = load(library_service.library_counts)
cols = st.columns(6)
for col, (label, value) in zip(cols, [
    ("Dossiers", counts.dossiers), ("Sources", counts.sources), ("Claims", counts.claims),
    ("Evidence", counts.evidence), ("Ideas", counts.ideas), ("Projects", counts.projects),
]):
    with col:
        stat_card(label, value)

st.write("")
search_tab, dossier_tab = st.tabs(["Search", "Dossiers"])

with search_tab:
    query = st.text_input("Search the library", key="lib_q",
                          placeholder="All words must appear, e.g. pepper Calicut August")
    projects = dict((pid, title) for pid, title, _ in load(project_service.all_projects))
    sessions = dict(load(research_service.session_choices))
    f1, f2, f3 = st.columns(3)
    project_id = f1.selectbox("Project", [None] + list(projects),
                              format_func=lambda v: "All projects" if v is None else projects[v], key="lib_project")
    session_id = f2.selectbox("Research", [None] + list(sessions),
                              format_func=lambda v: "All research" if v is None else sessions[v], key="lib_session")
    kinds = f3.multiselect("Types", list(KINDS), default=list(KINDS), format_func=lambda k: KIND_LABELS[k],
                           key="lib_kinds")
    with st.expander("More filters"):
        g1, g2 = st.columns(2)
        claim_statuses = g1.multiselect("Claim status", [s.value for s in ClaimStatus],
                                        format_func=lambda v: label_for(ClaimStatus, v), key="lib_cs")
        access_statuses = g2.multiselect("Source access", [a.value for a in AccessStatus],
                                         format_func=lambda v: label_for(AccessStatus, v), key="lib_as")

    results = load(search, query, SearchFilters(
        kinds=tuple(kinds) or KINDS, project_id=project_id, research_session_id=session_id,
        claim_statuses=tuple(claim_statuses), access_statuses=tuple(access_statuses)))
    total = len(results.hits)
    summary = " · ".join(f"{KIND_LABELS[k]}: {n}" for k, n in results.counts.items() if n)
    st.caption((f"{total} result{'s' if total != 1 else ''}" + (f" for “{query}”" if query else " (browsing)"))
               + (f" — {summary}" if summary else "")
               + ("" if query else " · document passages appear when you search"))
    if results.truncated_kinds:
        st.caption("Showing the first 50 of each type for: "
                   + ", ".join(KIND_LABELS[k] for k in results.truncated_kinds) + ". Refine the search to see more.")
    if not results.hits:
        empty_state("Nothing found" if query else "Nothing recorded yet",
                    "Try fewer or different words, or clear a filter." if query
                    else "Sources, claims and evidence you record will be searchable here.")
    for kind in KINDS:
        group = results.of(kind)
        if group:
            section_heading(f"{KIND_PLURALS[kind]} ({len(group)})")
            for hit in group:
                _html(hit_html(hit, query))
    if demo.samples_enabled():
        section_heading("Sample content")
        render_cards(demo.SAMPLE_DOSSIERS, dossier_card_html)

with dossier_tab:
    dossiers = load(library_service.list_dossiers)
    if not dossiers:
        empty_state("No dossiers yet", "Compile and save a dossier from the Research Studio's Dossier tab.")
    else:
        options = {d.id: f"{d.session_title} — v{d.version} ({d.updated_at:%d %b %Y})" for d in dossiers}
        picked = st.selectbox("Open dossier", list(options), format_func=lambda v: options[v], key="lib_dossier")
        record = dossier_service.get_dossier(picked)
        _html(card_html(record.title, badges=[badge_for(DossierStatus, record.status), (f"Version {record.version}", "neutral")],
                        meta=[f"Research: {record.session_title}", f"Saved {record.created_at:%d %b %Y %H:%M} UTC"],
                        footer=[f"Change note: {record.change_summary}" if record.change_summary else "No change note"]))
        d1, _ = st.columns([1, 3])
        d1.download_button("Download (.md)", record.content, file_name=f"dossier-{record.research_session_id}-v{record.version}.md",
                           mime="text/markdown", key=f"lib_dl_{record.id}")
        prev_version, diff = dossier_service.compare_with_previous(record.id)
        with st.expander(f"Changes since version {prev_version}" if prev_version else "Changes since previous version"):
            if prev_version is None:
                st.caption("This is the first saved version.")
            elif not diff:
                st.caption("No content changes since the previous version.")
            else:
                st.code(diff, language="diff")
        with st.container(border=True):
            st.markdown(record.content)
