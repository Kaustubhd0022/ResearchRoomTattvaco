"""Design-preview sample content.

Rules (spec: "clearly labelled demo content only where needed"; "no fabricated
research outputs"):
- Off by default; switched on per browser session from the sidebar.
- Never available when APP_ENV=production.
- Never written to the database.
- Every item has ``is_sample=True`` (components stamp it "Sample"), a title
  starting with "Sample", and wording that names no real person, place, event,
  archive or publication, and makes no real-world factual claim.
"""

from __future__ import annotations

import streamlit as st

from config import get_settings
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

SESSION_KEY = "show_samples"
_PLACEHOLDER = "Placeholder text for layout review. Not a research finding."


def samples_allowed() -> bool:
    try:
        return get_settings().app_env != "production"
    except Exception:
        return False


def samples_enabled() -> bool:
    return samples_allowed() and bool(st.session_state.get(SESSION_KEY, False))


def sample_banner() -> None:
    st.markdown(
        '<div class="rr-banner"><strong>Design preview.</strong> Items stamped '
        '<span class="rr-sample-stamp">Sample</span> are placeholders to show layout. '
        "They are not research, are not stored, and make no factual claims. "
        "Turn off <em>Show sample content</em> in the sidebar to hide them.</div>",
        unsafe_allow_html=True,
    )


SAMPLE_PROJECTS = [
    ProjectView(-1, "Sample project: limited series", _PLACEHOLDER, "limited_series", "active", None, 2, True),
    ProjectView(-2, "Sample project: documentary", _PLACEHOLDER, "documentary", "on_hold", None, 0, True),
]

SAMPLE_SESSIONS = [
    SessionView(-1, "Sample research session",
                "Sample question: how did a fictional river-port guild organise its trade?",
                "in_progress", "Sample region", "Sample period", None, 3, True),
    SessionView(-2, "Sample research session (draft)",
                "Sample question used to preview the draft state.",
                "draft", None, None, None, 0, True),
]

SAMPLE_DISCOVERIES = [
    DiscoveryView(-1, "Sample discovery: an unusual profession", _PLACEHOLDER,
                  "Unusual professions", 72, 64, "candidate", None, True),
    DiscoveryView(-2, "Sample discovery: a regional tradition", _PLACEHOLDER,
                  "Regional traditions", 58, 81, "under_review", None, True),
    DiscoveryView(-3, "Sample discovery: unscored lead", _PLACEHOLDER,
                  None, None, None, "candidate", None, True),
]

SAMPLE_SOURCES = [
    SourceView(-1, "Sample primary source title", "Sample Author", "Sample Archive",
               "c. 1900", "primary", "full_text_accessible", None, "SAMPLE/000/0", None, 2, True),
    SourceView(-2, "Sample inaccessible source", None, "Sample Publisher",
               None, "secondary", "inaccessible", None, None, None, 0, True),
]

_SAMPLE_EVIDENCE = (
    EvidenceView(-1, "Sample excerpt. Placeholder text standing in for a quoted passage.",
                 "page", "00", "Sample primary source title", "supports", True),
    EvidenceView(-2, "Sample excerpt showing how contradicting evidence is displayed.",
                 "section", "0.0", "Sample secondary source", "contradicts", True),
)

SAMPLE_CLAIMS = [
    ClaimView(-1, "Sample claim: placeholder statement showing a supported claim.",
              "factual", "supported", "medium",
              "Sample rationale: shows where the reviewer's reasoning appears.",
              "Sample research session", _SAMPLE_EVIDENCE[:1], 1, True),
    ClaimView(-2, "Sample claim: placeholder statement with conflicting evidence.",
              "factual", "disputed", "low",
              "Sample rationale: sources disagree; shown to preview the disputed state.",
              "Sample research session", _SAMPLE_EVIDENCE, 0, True),
    ClaimView(-3, "Sample claim: placeholder with no evidence yet.",
              "factual", "unsupported", "unassessed", None,
              "Sample research session", (), 0, True),
]

SAMPLE_DOSSIERS = [
    DossierView(-1, "Sample dossier", 2, "in_review", "Sample research session", None, True),
]

SAMPLE_IDEAS = [
    IdeaView(-1, "Sample concept: limited series", "Sample logline: placeholder text for layout review.",
             "limited_series", "exploring", 68, 3, True),
    IdeaView(-2, "Sample concept: documentary", "Sample logline: placeholder text for layout review.",
             "documentary", "shortlisted", None, 1, True),
]

ALL_SAMPLES = (
    SAMPLE_PROJECTS + SAMPLE_SESSIONS + SAMPLE_DISCOVERIES + SAMPLE_SOURCES
    + SAMPLE_CLAIMS + SAMPLE_DOSSIERS + SAMPLE_IDEAS
)
