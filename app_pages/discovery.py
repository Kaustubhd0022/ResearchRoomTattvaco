"""Discovery Feed — candidate subjects (spec §00 5.2, §02.4).

Lists stored discovery items with working filters. Proactive subject discovery
(candidate → checks → editorial review → feed) arrives in a later milestone.
Source search for a specific question is in the Research Studio.
"""

import streamlit as st

from core.enums import DiscoveryStatus
from services import library_service as library
from ui import demo
from ui.components import discovery_card_html, empty_state, render_cards, unavailable_note
from ui.guards import load, require_database
from ui.layout import page_header, section_heading
from ui.status import label_for

SUGGESTED_CATEGORIES = [
    "Historical events", "Forgotten personalities", "Cultural practices", "Communities",
    "Geographic mysteries", "Social movements", "Unusual professions",
    "Scientific developments", "Regional traditions", "Unexplored historical connections",
]

page_header(
    "Discovery Feed",
    "Unusual and compelling real-world subjects worth investigating. Every candidate "
    "passes relevance, novelty and duplicate checks, then editorial review.",
    eyebrow="Workspace",
)
require_database()

search_col, button_col = st.columns([5, 1], vertical_alignment="bottom")
with search_col:
    st.text_input(
        "Discover subjects",
        placeholder="e.g. river-port trading communities in the nineteenth century",
        disabled=True,
    )
with button_col:
    st.button("Discover", disabled=True, width="stretch")
unavailable_note("a later milestone", "Proactive subject discovery")
st.caption("To search scholarly sources for a specific research question, use the Research Studio.")

stored_categories = load(library.discovery_categories)
category_options = sorted(set(SUGGESTED_CATEGORIES) | set(stored_categories))

f1, f2 = st.columns(2)
with f1:
    categories = st.multiselect("Category", category_options, placeholder="All categories")
with f2:
    statuses = st.multiselect(
        "Review status",
        [s.value for s in DiscoveryStatus],
        format_func=lambda v: label_for(DiscoveryStatus, v),
        placeholder="All statuses",
    )

items = load(library.list_discoveries, categories or None, statuses or None)
if demo.samples_enabled():
    items += [
        d for d in demo.SAMPLE_DISCOVERIES
        if (not categories or d.category in categories) and (not statuses or d.status in statuses)
    ]

section_heading(f"Candidates ({len(items)})")
if items:
    render_cards(items, discovery_card_html, columns=2)
elif categories or statuses:
    empty_state("No matches", "No discovery items match these filters.", "Clear a filter to widen the search.")
else:
    empty_state(
        "The feed is empty",
        "Nothing has been discovered yet. Candidates will appear here after discovery runs "
        "and before editorial review.",
        "Relevance and novelty scores are editorial aids, not measures of truth.",
    )
