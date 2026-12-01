"""Idea Lab — creative directions grounded in verified research (spec §00 5.4, §02.3, §11.3)."""

import streamlit as st

from config import get_settings
from core.access import can
from core.enums import CreativeStatus, ProductionFormat
from core.exceptions import AIError, ResearchRoomError
from prompts.creative_ideation import OPPORTUNITY_WEIGHTS
from services import idea_service, research_service
from ui import demo
from ui.components import concept_html, empty_state, epistemic_legend, idea_card_html, render_cards
from ui.guards import load, require_database
from ui.layout import page_header, section_heading
from ui.status import label_for

ACTIVE_KEY = "rs_active_session"  # shared with the Research Studio and Evidence Centre


def _html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


page_header(
    "Idea Lab",
    "Explore the cinematic possibilities within verified research. Several directions, never one "
    "automatic winner, and every element labelled for what it is.",
    eyebrow="Workspace",
)
require_database()
settings = get_settings()

with st.expander("How knowledge is labelled", expanded=False):
    epistemic_legend()
    st.caption("Labels are re-checked against the research every time a concept is shown: an element "
               "appears as a verified fact only while it cites a claim that is currently supported.")

choices = dict(load(research_service.session_choices))
if not choices:
    empty_state("No research yet", "Ideas are developed from verified research. Start in the Research Studio.")
    if demo.samples_enabled():
        section_heading("Sample layout")
        render_cards(demo.SAMPLE_IDEAS, idea_card_html, columns=2)
    st.stop()

if st.session_state.get(ACTIVE_KEY) not in choices:
    raw = st.query_params.get("session")
    st.session_state[ACTIVE_KEY] = int(raw) if raw and raw.isdigit() and int(raw) in choices else next(iter(choices))
sid = st.selectbox("Research session", list(choices), index=list(choices).index(st.session_state[ACTIVE_KEY]),
                   format_func=lambda v: choices[v])
st.session_state[ACTIVE_KEY] = sid
st.query_params["session"] = str(sid)

claims = load(idea_service.eligible_claims, sid)
supported = [c for c in claims if c.status == "supported"]
disputed = [c for c in claims if c.status == "disputed"]

section_heading("Develop creative directions")
st.caption(f"The model sees only this research's verified claims: {len(supported)} supported"
           + (f" and {len(disputed)} disputed (offered as disputed)" if disputed else "") + ".")
with st.form("ideate", border=False):
    c1, c2 = st.columns([3, 1])
    formats = c1.multiselect("Preferred formats (optional)", idea_service.FORMATS,
                             format_func=lambda v: label_for(ProductionFormat, v))
    count = c2.slider("Concepts", 1, 4, 3)
    can_generate = settings.ai_ready and bool(supported) and can("research.write")
    submitted = st.form_submit_button("Generate creative directions", type="primary", disabled=not can_generate)
if not supported:
    st.caption("Verify at least one claim as supported in the Evidence Centre to develop creative directions.")
elif not settings.ai_ready:
    st.caption("AI is not configured. Set a provider, key and model in `.env` (see Settings).")
if submitted:
    try:
        with st.spinner("Developing concepts from the verified research…"):
            new_ids = idea_service.generate_concepts(sid, formats=formats or None, count=count)
        st.toast(f"{len(new_ids)} concept{'s' if len(new_ids) != 1 else ''} added")
        st.rerun()
    except (AIError, ResearchRoomError) as exc:
        st.error(getattr(exc, "user_message", str(exc)) if isinstance(exc, AIError) else str(exc))

with st.expander("Story opportunity scoring framework"):
    st.table({"Dimension": [idea_service.DIMENSION_LABELS[k] for k in OPPORTUNITY_WEIGHTS],
              "Maximum": list(OPPORTUNITY_WEIGHTS.values())})
    st.caption("85–100 strong development candidate · 70–84 promising · 55–69 further exploration required · "
               "below 55 limited current story potential. Editorial aids, not predictions of commercial success, "
               "and kept separate from research quality.")

st.write("")
status_filter = st.pills("Show", [s.value for s in CreativeStatus], selection_mode="multi",
                         format_func=lambda v: label_for(CreativeStatus, v), key=f"idea_filter_{sid}")
ideas = load(idea_service.session_ideas, sid, list(status_filter) or None)
section_heading(f"Concepts ({len(ideas)})")
if not ideas:
    empty_state("No concepts yet" if not status_filter else "No concepts with this status",
                "Generated concepts are saved here, linked to the claims they rely on.")
for idea in ideas:
    _html(concept_html(idea))
    e1, e2 = st.columns(2)
    with e1.expander("Score breakdown"):
        st.table({"Dimension": [idea_service.DIMENSION_LABELS[k] for k in OPPORTUNITY_WEIGHTS],
                  "Score": [idea.scores.get(k, 0) for k in OPPORTUNITY_WEIGHTS],
                  "Maximum": list(OPPORTUNITY_WEIGHTS.values())})
        if idea.score_rationale:
            st.caption(idea.score_rationale)
        for f in idea.format_suitability:
            st.caption(f"**{label_for(ProductionFormat, f['format'])}** ({f['suitability']}): {f['rationale']}")
    with e2.expander("Editorial decision"):
        with st.form(f"decide_{idea.id}", border=False):
            new_status = st.selectbox("Status", [s.value for s in CreativeStatus],
                                      index=[s.value for s in CreativeStatus].index(idea.creative_status),
                                      format_func=lambda v: label_for(CreativeStatus, v), key=f"cs_{idea.id}")
            note = st.text_area("Editorial note", value=idea.editorial_note or "", key=f"cn_{idea.id}", height=70)
            if st.form_submit_button("Save decision"):
                idea_service.set_creative_status(idea.id, CreativeStatus(new_status), note)
                st.rerun()
        st.caption("Shortlisted and in-development concepts appear in the dossier's Creative directions section.")

if demo.samples_enabled():
    section_heading("Sample content")
    render_cards(demo.SAMPLE_IDEAS, idea_card_html, columns=2)
