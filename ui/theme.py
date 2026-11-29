"""Global look of the app: fonts and CSS for Streamlit's native widgets.

Colours, fonts and corner radius are set in .streamlit/config.toml wherever Streamlit
offers a theme key. This module covers the rest: it loads the fonts and turns the native
widgets into the parts of a fintech app (cards, pill buttons, large figures).

Only stable hooks are used as selectors: ``data-testid`` attributes and the ``st-key-*``
classes that Streamlit derives from the ``key`` of a container. Never hashed class names.
"""

import streamlit as st

from ui import tokens as t

FONT_URL = (
    "https://fonts.googleapis.com/css2"
    "?family=Inter:wght@400;500;600;700;800"
    "&family=JetBrains+Mono:wght@400;500;600"
    "&display=swap"
)
CONTENT_WIDTH = "1240px"
SIDEBAR_WIDTH = "300px"
# plot height (ui.charts) + legend and axis
CHART_SPACE = {"cumulative": 370 + 70, "drawdown": 330 + 70, "calendar": 270 + 70, "allocation": 250 + 90}
FIGURES = "font-variant-numeric: tabular-nums lining-nums; font-feature-settings: 'tnum' 1, 'lnum' 1;"


def _css() -> str:
    return f"""
@import url('{FONT_URL}');

/* ---------- page ------------------------------------------------------------ */
.stApp {{ background: {t.CANVAS}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stDecoration"], [data-testid="stAppDeployButton"] {{ display: none; }}
[data-testid="stMainBlockContainer"] {{
  max-width: {CONTENT_WIDTH}; padding: 3rem 2rem 4rem;   /* top: room for the panel toggle */
}}
@media (max-width: 720px) {{
  [data-testid="stMainBlockContainer"] {{ padding: 3.25rem 1rem 3rem; }}
}}

/* ---------- cards: every container with a key that starts with "card" ------ */
[class*="st-key-card"] {{
  background: {t.SURFACE}; border: 1px solid {t.LINE}; border-radius: {t.RADIUS};
  padding: 1.35rem 1.5rem 1.25rem; box-shadow: {t.SHADOW};
}}
[class*="st-key-card"] [data-testid="stVegaLiteChart"] {{ margin-top: 0.25rem; }}
/* Each chart keeps its height while it is redrawn. Otherwise the page gets shorter for a
   moment when an input changes, and a reader who has scrolled down is thrown back up. */
.st-key-chart_cumulative {{ min-height: {CHART_SPACE["cumulative"]}px; }}
.st-key-chart_drawdown {{ min-height: {CHART_SPACE["drawdown"]}px; }}
.st-key-chart_calendar {{ min-height: {CHART_SPACE["calendar"]}px; }}
.st-key-chart_allocation {{ min-height: {CHART_SPACE["allocation"]}px; }}
[data-testid="stMain"] {{ overflow-anchor: auto; }}
@media (max-width: 720px) {{
  [class*="st-key-card"] {{ padding: 1.1rem 1rem 1rem; border-radius: 16px; }}
}}

/* ---------- key figures (st.metric) ---------------------------------------- */
[data-testid="stMetric"] {{
  background: {t.SURFACE}; border: 1px solid {t.LINE}; border-radius: {t.RADIUS};
  padding: 1.1rem 1.25rem 1rem; box-shadow: {t.SHADOW}; height: 100%;
}}
[data-testid="stMetricLabel"] p {{
  font-size: 0.8125rem; font-weight: 500; color: {t.INK_SOFT}; letter-spacing: 0;
}}
[data-testid="stMetricValue"] {{
  font-family: {t.FONT_BODY}; font-weight: 700; font-size: 2rem; line-height: 1.15;
  letter-spacing: -0.02em; color: {t.INK}; {FIGURES} padding: 0.15rem 0 0.35rem;
}}
[data-testid="stMetricDelta"] {{
  font-size: 0.8125rem; font-weight: 600; {FIGURES}
}}
[data-testid="stMetricDelta"] > div {{
  border-radius: 999px; padding: 0.12rem 0.6rem;
}}

/* ---------- sidebar: the scenario panel ------------------------------------ */
[data-testid="stSidebar"] {{ border-right: 1px solid {t.LINE}; }}
/* On a computer the panel is a fixed part of the app: it cannot be closed, dragged wider or
   narrower, and its content fits without scrolling. On a phone it stays a drawer (»). */
@media (min-width: 768px) {{
  [data-testid="stSidebar"] {{
    width: {SIDEBAR_WIDTH} !important; min-width: {SIDEBAR_WIDTH} !important;
    max-width: {SIDEBAR_WIDTH} !important; transform: none !important;
  }}
  [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarResizeHandle"],
  [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
  [data-testid="stSidebarHeader"] {{ height: 1.25rem; min-height: 0; padding: 0; }}
  [data-testid="stSidebarContent"] {{ overscroll-behavior: contain; scrollbar-width: none; }}
  [data-testid="stSidebarContent"]::-webkit-scrollbar {{ display: none; }}
  [data-testid="stSidebarUserContent"] {{ padding-bottom: 1rem; }}
  [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {{ gap: 0.7rem; }}
}}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{
  font-weight: 600; font-size: 0.875rem; color: {t.INK};
}}
[data-testid="stSidebar"] [data-testid="stSliderThumbValue"] {{
  font-family: {t.FONT_MONO}; font-weight: 600; color: {t.ACCENT}; {FIGURES}
}}
[data-testid="stSidebar"] [data-testid="stSliderTickBar"] {{
  font-family: {t.FONT_MONO}; font-size: 0.6875rem; color: {t.INK_FAINT};
}}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ color: {t.INK_SOFT}; }}
/* preset buttons: a 2 x 2 grid of pills */
[class*="st-key-preset"] button {{
  width: 100%; min-height: 2.35rem; padding: 0.25rem 0.5rem; border: 1px solid {t.LINE};
  background: {t.CANVAS}; color: {t.INK}; font-weight: 500; font-size: 0.8125rem;
  white-space: nowrap;
}}
[class*="st-key-preset"] button:hover {{
  border-color: {t.ACCENT}; color: {t.ACCENT}; background: {t.ACCENT_SOFT};
}}
[class*="st-key-preset"] button:disabled {{
  border-color: {t.ACCENT}; background: {t.ACCENT}; color: #FFFFFF; opacity: 1;
}}
.st-key-reset button {{
  width: 100%; border: 1px solid {t.LINE}; background: {t.SURFACE}; font-weight: 600;
}}

/* ---------- status banner (st.success / st.info) --------------------------- */
[data-testid="stAlertContainer"] {{
  border-radius: 14px; border: 1px solid {t.LINE}; padding: 0.7rem 1rem;
  font-size: 0.9rem;
}}
[data-testid="stAlertContentSuccess"], [data-testid="stAlertContentInfo"] {{ color: {t.INK}; }}

/* ---------- small parts ----------------------------------------------------- */
[data-testid="stExpander"] details {{
  background: {t.SURFACE}; border: 1px solid {t.LINE}; border-radius: {t.RADIUS};
  box-shadow: {t.SHADOW};
}}
[data-testid="stExpander"] summary {{ font-weight: 600; padding: 1rem 1.25rem; }}
[data-testid="stExpanderDetails"] {{ padding: 0 1.25rem 1.25rem; }}
[data-testid="stDownloadButton"] button {{
  background: {t.INK}; color: #FFFFFF; border: 0; font-weight: 600; padding: 0.55rem 1.25rem;
}}
[data-testid="stDownloadButton"] button:hover {{ background: {t.ACCENT}; color: #FFFFFF; }}
[data-testid="stCaptionContainer"] p {{ color: {t.INK_SOFT}; }}
[data-testid="stElementToolbar"] {{ display: none; }}

@media (prefers-reduced-motion: reduce) {{
  .stApp * {{ transition-duration: 0.01ms !important; animation-duration: 0.01ms !important; }}
}}
"""


def apply_theme() -> None:
    """Inject the global stylesheet. Call once, right after st.set_page_config."""
    st.html(f"<style>{_css()}</style>")
