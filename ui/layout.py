"""Page-level layout helpers."""

from __future__ import annotations

from html import escape

import streamlit as st

PRODUCT_NAME = "Research Room"
PRODUCT_TAGLINE = "Discover the world. Understand its stories. Find the cinema within them."


def page_header(title: str, subtitle: str | None = None, eyebrow: str | None = None) -> None:
    if eyebrow:
        st.markdown(f'<div class="rr-eyebrow">{escape(eyebrow)}</div>', unsafe_allow_html=True)
    st.title(title, anchor=False)
    if subtitle:
        st.markdown(f'<div class="rr-subtitle">{escape(subtitle)}</div>', unsafe_allow_html=True)
    st.markdown('<hr class="rr-rule"/>', unsafe_allow_html=True)

    from ui.demo import sample_banner, samples_enabled

    if samples_enabled():
        sample_banner()


def section_heading(title: str) -> None:
    st.subheader(title, anchor=False)


def sidebar_brand() -> None:
    with st.sidebar:
        st.markdown(
            f'<div class="rr-brand">{PRODUCT_NAME}</div>'
            f'<div class="rr-brand-tag">{PRODUCT_TAGLINE}</div>',
            unsafe_allow_html=True,
        )
