"""Dark Cinematic Editorial theme (spec §06).

Base colours are also set in .streamlit/config.toml so Streamlit's own widgets
match; this module adds editorial typography and component styles. Keep all
styling here rather than in page files.
"""

import streamlit as st

PALETTE = {
    "background": "#101114",
    "sidebar": "#17181D",
    "panel": "#191B20",
    "panel_elevated": "#22242A",
    "border": "#303139",
    "text_primary": "#EAE7E1",
    "text_secondary": "#AAA9A5",
    "text_muted": "#777A82",
    "accent_gold": "#C9A46A",
    "success": "#6DAA86",
    "warning": "#D5A75B",
    "error": "#CF7474",
    "info": "#7EA6C8",
}

SERIF_STACK = '"Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif'



def _css() -> str:
    p = PALETTE
    return f"""
<style>
:root {{
  --rr-bg: {p['background']}; --rr-panel: {p['panel']}; --rr-panel-2: {p['panel_elevated']};
  --rr-border: {p['border']}; --rr-text: {p['text_primary']}; --rr-text-2: {p['text_secondary']};
  --rr-muted: {p['text_muted']}; --rr-gold: {p['accent_gold']};
  --rr-success: {p['success']}; --rr-warning: {p['warning']}; --rr-error: {p['error']}; --rr-info: {p['info']};
}}
/* Body font comes from Streamlit's theme; do not override it broadly here,
   or Streamlit's Material icon font breaks. */
h1, h2, h3, h4 {{ font-family: {SERIF_STACK} !important; font-weight: 500 !important;
  letter-spacing: 0.01em; color: var(--rr-text); }}
[data-testid="stSidebar"] {{ border-right: 1px solid var(--rr-border); }}
.block-container {{ max-width: 1200px; padding-top: 2.5rem; }}

.rr-eyebrow {{ color: var(--rr-gold); font-size: 0.75rem; letter-spacing: 0.18em;
  text-transform: uppercase; margin-bottom: 0.25rem; }}
.rr-subtitle {{ color: var(--rr-text-2); font-size: 1.02rem; max-width: 52rem; margin-top: -0.4rem; }}
.rr-rule {{ border: 0; border-top: 1px solid var(--rr-border); margin: 1.25rem 0 1.75rem; }}

.rr-panel {{ background: var(--rr-panel); border: 1px solid var(--rr-border); border-radius: 6px;
  padding: 1.1rem 1.25rem; margin-bottom: 1rem; }}
.rr-panel h4 {{ margin: 0 0 0.35rem; font-size: 1.05rem; }}
.rr-panel p {{ color: var(--rr-text-2); margin: 0; line-height: 1.55; }}

.rr-stat {{ background: var(--rr-panel); border: 1px solid var(--rr-border); border-radius: 6px;
  padding: 0.9rem 1.1rem; }}
.rr-stat-label {{ color: var(--rr-muted); font-size: 0.78rem; letter-spacing: 0.08em; text-transform: uppercase; }}
.rr-stat-value {{ font-family: {SERIF_STACK}; font-size: 2rem; color: var(--rr-text); line-height: 1.2; }}
.rr-stat-note {{ color: var(--rr-muted); font-size: 0.8rem; }}

.rr-empty {{ border: 1px dashed var(--rr-border); border-radius: 6px; padding: 1.4rem 1.25rem;
  text-align: left; margin-bottom: 1rem; }}
.rr-empty h4 {{ margin: 0 0 0.3rem; font-size: 1.02rem; color: var(--rr-text); }}
.rr-empty p {{ color: var(--rr-text-2); margin: 0; }}
.rr-empty .rr-hint {{ color: var(--rr-muted); font-size: 0.85rem; margin-top: 0.5rem; }}

.rr-badge {{ display: inline-block; font-size: 0.72rem; letter-spacing: 0.06em; text-transform: uppercase;
  padding: 0.12rem 0.5rem; border-radius: 3px; border: 1px solid currentColor; font-weight: 600; }}
.rr-badge-success {{ color: var(--rr-success); }} .rr-badge-warning {{ color: var(--rr-warning); }}
.rr-badge-error {{ color: var(--rr-error); }} .rr-badge-info {{ color: var(--rr-info); }}
.rr-badge-neutral {{ color: var(--rr-text-2); }} .rr-badge-accent {{ color: var(--rr-gold); }}

.rr-roadmap {{ border-left: 2px solid var(--rr-gold); background: var(--rr-panel); padding: 1rem 1.25rem;
  border-radius: 0 6px 6px 0; margin-bottom: 1.25rem; }}
.rr-roadmap p {{ color: var(--rr-text-2); margin: 0.35rem 0 0; }}
.rr-roadmap ul {{ color: var(--rr-text-2); margin: 0.5rem 0 0 1rem; padding: 0; }}

.rr-card {{ background: var(--rr-panel); border: 1px solid var(--rr-border); border-radius: 6px;
  padding: 1rem 1.2rem; margin-bottom: 0.9rem; }}
.rr-card-sample {{ border-style: dashed; border-color: var(--rr-gold); }}
.rr-card-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 0.75rem; }}
.rr-card-head h4 {{ margin: 0 0 0.4rem; font-size: 1.05rem; line-height: 1.35; }}
.rr-card p {{ color: var(--rr-text-2); margin: 0.45rem 0 0; line-height: 1.55; }}
.rr-card-foot {{ color: var(--rr-muted); font-size: 0.8rem; margin-top: 0.7rem;
  padding-top: 0.55rem; border-top: 1px solid var(--rr-border); }}
.rr-badges {{ display: flex; flex-wrap: wrap; gap: 0.35rem; margin-bottom: 0.35rem; }}
.rr-sample-stamp {{ flex: none; font-size: 0.66rem; font-weight: 700; letter-spacing: 0.14em;
  text-transform: uppercase; color: var(--rr-bg); background: var(--rr-gold);
  padding: 0.1rem 0.45rem; border-radius: 2px; }}
.rr-banner {{ border: 1px dashed var(--rr-gold); color: var(--rr-text-2); border-radius: 6px;
  padding: 0.7rem 1rem; margin-bottom: 1.25rem; font-size: 0.9rem; }}

.rr-steps {{ list-style: none; display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 0.6rem; padding: 0; margin: 0 0 1.5rem; }}
.rr-step {{ background: var(--rr-panel); border: 1px solid var(--rr-border); border-radius: 6px;
  padding: 0.7rem 0.8rem; }}
.rr-step-current {{ border-color: var(--rr-gold); }}
.rr-step-num {{ font-family: {SERIF_STACK}; color: var(--rr-muted); font-size: 0.9rem; }}
.rr-step-title {{ color: var(--rr-text); font-size: 0.92rem; margin: 0.15rem 0 0.4rem; }}
.rr-step-note {{ color: var(--rr-muted); font-size: 0.75rem; margin-top: 0.35rem; }}

.rr-cite {{ font-size: 0.86rem; color: var(--rr-text-2); border-left: 2px solid var(--rr-border);
  padding: 0.2rem 0 0.2rem 0.75rem; margin-top: 0.6rem; line-height: 1.5; }}
.rr-cite-where {{ color: var(--rr-muted); font-size: 0.8rem; }}
.rr-cite-note {{ color: var(--rr-warning); font-size: 0.8rem; margin-top: 0.2rem; }}
.rr-url {{ word-break: break-all; }}

.rr-evidence-list {{ margin-top: 0.6rem; }}
.rr-evidence {{ background: var(--rr-panel-2); border-left: 3px solid var(--rr-border);
  border-radius: 0 4px 4px 0; padding: 0.55rem 0.8rem; margin-top: 0.5rem; }}
.rr-evidence-supports {{ border-left-color: var(--rr-success); }}
.rr-evidence-partially_supports {{ border-left-color: var(--rr-info); }}
.rr-evidence-contradicts {{ border-left-color: var(--rr-error); }}
.rr-evidence blockquote {{ margin: 0.4rem 0; color: var(--rr-text); font-family: {SERIF_STACK};
  font-size: 0.95rem; line-height: 1.5; border: 0; padding: 0; }}
.rr-rationale {{ color: var(--rr-text-2); font-size: 0.88rem; margin-top: 0.5rem; }}
.rr-warn-text {{ color: var(--rr-warning); margin-top: 0.4rem; }}

.rr-score-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-top: 0.6rem; }}
.rr-score {{ margin-top: 0.5rem; }}
.rr-score-track {{ height: 4px; background: var(--rr-panel-2); border-radius: 2px; margin-top: 0.25rem; }}
.rr-score-fill {{ height: 4px; background: var(--rr-gold); border-radius: 2px; }}

.rr-legend {{ display: grid; gap: 0.45rem; margin-bottom: 1rem; }}
.rr-legend-row {{ display: flex; gap: 0.75rem; align-items: baseline; color: var(--rr-text-2); font-size: 0.88rem; }}
.rr-legend-row .rr-badge {{ flex: none; min-width: 12.5rem; text-align: center; }}

.rr-plan {{ color: var(--rr-text-2); line-height: 1.55; }}
.rr-plan-q {{ font-family: {SERIF_STACK}; font-size: 1.15rem; color: var(--rr-text); margin-bottom: 0.6rem; }}
.rr-plan h5 {{ color: var(--rr-gold); font-size: 0.75rem; letter-spacing: 0.12em; text-transform: uppercase;
  margin: 1rem 0 0.3rem; font-family: inherit !important; }}
.rr-plan ul {{ margin: 0 0 0 1.1rem; padding: 0; }}
.rr-abstract {{ color: var(--rr-text-2); font-size: 0.88rem; margin-top: 0.6rem; line-height: 1.5; }}

.rr-passage {{ color: var(--rr-text); font-family: {SERIF_STACK}; font-size: 0.95rem; line-height: 1.6;
  margin-top: 0.5rem; }}
.rr-element-group {{ margin-top: 0.8rem; }}
.rr-element-group ul {{ margin: 0.35rem 0 0 1.1rem; padding: 0; color: var(--rr-text-2); line-height: 1.5; }}
.rr-element-group li {{ margin-bottom: 0.35rem; }}
mark {{ background: rgba(201, 164, 106, 0.28); color: inherit; padding: 0 0.1rem; border-radius: 2px; }}

.rr-meta {{ color: var(--rr-muted); font-size: 0.82rem; }}
.rr-brand {{ font-family: {SERIF_STACK}; font-size: 1.35rem; color: var(--rr-text); }}
.rr-brand-tag {{ color: var(--rr-muted); font-size: 0.78rem; line-height: 1.4; }}
</style>
"""


def apply_theme() -> None:
    st.markdown(_css(), unsafe_allow_html=True)
