"""Dashboard — central workspace overview (spec §00 5.1).

Shows only real data from the database; samples appear only in design preview.
"""

import streamlit as st

from services import library_service as library
from services.workspace_service import get_workspace_overview
from ui import demo
from ui.components import (
    claim_panel_html,
    discovery_card_html,
    dossier_card_html,
    empty_state,
    project_card_html,
    render_cards,
    research_card_html,
    stat_card,
)
from ui.guards import load, require_database
from ui.layout import page_header, section_heading

page_header(
    "Dashboard",
    "Your research workspace at a glance: active projects, sessions in progress, "
    "and evidence waiting for review.",
    eyebrow="Workspace",
)
require_database()

overview = load(get_workspace_overview)
sessions = load(library.list_sessions)[:5]
projects = [p for p in load(library.list_projects) if p.status == "active"][:4]
pending = load(library.list_claims, ["pending_review"])[:3]
dossiers = load(library.list_dossiers)[:3]
saved = load(library.list_discoveries, statuses=["approved"])[:3]

if demo.samples_enabled():
    sessions += demo.SAMPLE_SESSIONS
    projects += [p for p in demo.SAMPLE_PROJECTS if p.status == "active"]
    pending += demo.SAMPLE_CLAIMS[:1]
    dossiers += demo.SAMPLE_DOSSIERS
    saved += demo.SAMPLE_DISCOVERIES[:1]

cols = st.columns(5)
stats = [
    ("Active projects", overview.active_projects),
    ("Research in progress", overview.active_research_sessions),
    ("Claims awaiting review", overview.claims_pending_review),
    ("Dossiers", overview.dossiers),
    ("Discoveries to review", overview.discoveries_awaiting_review),
]
for col, (label, value) in zip(cols, stats):
    with col:
        stat_card(label, value)
if demo.samples_enabled():
    st.caption("Counts always reflect stored data only. Sample items are never counted.")

st.write("")
left, right = st.columns([3, 2], gap="large")

with left:
    section_heading("Recent research sessions")
    if sessions:
        render_cards(sessions, research_card_html)
    else:
        empty_state(
            "No research sessions yet",
            "Research sessions hold a question, its plan, the sources found and the claims checked.",
            "Start one in the Research Studio.",
        )

    section_heading("Pending evidence reviews")
    if pending:
        render_cards(pending, claim_panel_html)
    else:
        empty_state(
            "Nothing waiting for review",
            "Claims marked pending review will appear here for a human decision.",
        )

with right:
    section_heading("Active projects")
    if projects:
        render_cards(projects, project_card_html)
    else:
        empty_state("No projects yet", "Projects group research by film, series or documentary.")

    section_heading("Recent dossiers")
    if dossiers:
        render_cards(dossiers, dossier_card_html)
    else:
        empty_state("No dossiers yet", "Cited research dossiers will be listed here.")

    section_heading("Saved discoveries")
    if saved:
        render_cards(saved, discovery_card_html)
    else:
        empty_state("No saved discoveries", "Approved subjects from the Discovery Feed appear here.")
