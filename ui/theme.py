"""Global look of the app: fonts and CSS for Streamlit's native widgets.

Colours, fonts and corner radius are set in .streamlit/config.toml wherever Streamlit
offers a theme key. This module covers the rest: it loads the fonts and restyles the
native widgets so that the page reads like a printed fund factsheet (paper, ink,
hairline rules, tabular figures, one accent colour).

Only stable ``data-testid`` hooks are used as selectors, never the hashed class names.
"""

import streamlit as st

from ui import tokens as t

# Weights actually used: body 400/500/600 (+ italic), figures 400/500, headings 400-600.
FONT_URL = (
    "https://fonts.googleapis.com/css2"
    "?family=IBM+Plex+Mono:wght@400;500"
    "&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400"
    "&family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..600"
    "&display=swap"
)

RADIUS = "2px"
CONTENT_WIDTH = "1180px"
CHART_BLANK = "19px"               # measured empty space below the plot in ui.charts
FIGURES = "font-variant-numeric: tabular-nums lining-nums; font-feature-settings: 'tnum' 1, 'lnum' 1;"


def _css() -> str:
    return f"""
@import url('{FONT_URL}');

/* ---------------------------------------------------------------- 1. Page */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
    background: {t.PAPER};
    color: {t.INK};
}}
[data-testid="stHeader"] {{
    background: {t.PAPER};                /* opaque: the page scrolls underneath it */
    height: 3.25rem;
    min-height: 3.25rem;
}}
[data-testid="stToolbar"] {{ height: 3.25rem; min-height: 3.25rem; }}
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"],
[data-testid="stToolbarActions"], [data-testid="stDecoration"] {{
    display: none !important;
}}
[data-testid="stMainBlockContainer"] {{
    max-width: {CONTENT_WIDTH};
    padding: 3.75rem 2.5rem 4rem;
    margin-left: auto;
    margin-right: auto;
}}
.stApp ::selection {{ background: {t.ACCENT_TINT}; }}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
[data-testid="stExpander"] summary p {{
    font-variant-numeric: lining-nums;    /* also when the serif falls back to Georgia */
    font-feature-settings: 'lnum' 1;
}}

/* "Open the sidebar" control (shown while the sidebar is collapsed, always on phones) */
[data-testid="stExpandSidebarButton"] {{
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    min-height: 2.4rem;                   /* 36 px hit area */
    min-width: 2.4rem;
    padding: 0 0.7rem 0 0.4rem;
    background: {t.PAPER};
    color: {t.INK};
    border: 1px solid {t.INK_SOFT};
    border-radius: {RADIUS};
}}
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"],
[data-testid="stExpandSidebarButton"] span {{ color: {t.INK}; }}
[data-testid="stExpandSidebarButton"]::after {{
    content: "Assumptions";
    font-family: {t.FONT_BODY};
    font-size: 0.8rem;
    font-weight: 500;
    line-height: 1;
    color: {t.INK};
}}
[data-testid="stExpandSidebarButton"]:hover {{ background: {t.SURFACE}; border-color: {t.INK}; }}

/* ------------------------------------------------------------- 2. Sidebar */
[data-testid="stSidebar"] {{
    background: {t.SIDEBAR};
    border-right: 1px solid {t.RULE};
    box-shadow: none;
}}
[data-testid="stSidebar"] h2 {{
    font-family: {t.FONT_DISPLAY};
    font-size: 1.45rem;
    font-weight: 500;
    letter-spacing: -0.005em;
    padding: 0 0 0.6rem;
    margin-bottom: 0.15rem;
    border-bottom: 1px solid {t.INK};
}}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {{
    font-size: 0.82rem;
    font-weight: 500;
    line-height: 1.35;
    color: {t.INK};
}}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {{
    font-size: 0.88rem;
}}
[data-testid="stTooltipIcon"] button {{ color: {t.INK_SOFT}; }}
[data-testid="stTooltipIcon"] button:hover {{ color: {t.INK}; }}

/* Sliders: the current value and the end labels are figures */
[data-testid="stSliderThumbValue"], [data-testid="stSliderThumbValue"] p {{
    font-family: {t.FONT_MONO};
    font-size: 0.8rem;
    font-weight: 500;
    color: {t.ACCENT_TEXT};
    {FIGURES}
}}
[data-testid="stSliderTickBar"], [data-testid="stSliderTickBar"] p {{
    font-family: {t.FONT_MONO};
    font-size: 0.7rem;
    color: {t.INK_SOFT};
    {FIGURES}
}}
[data-testid="stSliderTickBar"] {{ opacity: 1 !important; }}   /* min / max always visible */

/* Quiet outlined button ("Reset to prospectus defaults") */
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {{
    background: transparent;
    color: {t.INK};
    border: 1px solid {t.INK};
    border-radius: {RADIUS};
    box-shadow: none;
    min-height: 2.3rem;
    transition: background-color 120ms ease, border-color 120ms ease;
}}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] p {{
    font-size: 0.82rem;
    font-weight: 500;
}}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:disabled p {{ font-weight: 400; }}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
    background: {t.SURFACE};
    border-color: {t.INK};
    color: {t.INK};
}}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:active:not(:disabled) {{
    background: {t.INK};
    border-color: {t.INK};
    color: {t.PAPER};
}}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:disabled {{
    background: transparent;
    color: {t.INK_SOFT};
    border: 1px solid {t.RULE};
    cursor: not-allowed;
    opacity: 1;
}}

/* -------------------------------------------------- 3. KPI strip (metric) */
/* An unboxed row of figures: ink rule on top, hairline dividers between columns. */
[data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {{
    gap: 0;
    border-top: 1px solid {t.INK};
    border-bottom: 1px solid {t.RULE};
}}
[data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"] {{
    padding: 0.8rem 1.1rem 0.75rem;
    border-left: 1px solid {t.RULE};
    min-width: 0;
}}
[data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"]:first-child {{
    padding-left: 0;
    border-left: 0;
}}
[data-testid="stMetric"] {{
    background: transparent;
    border: 0;
    border-radius: 0;
    box-shadow: none;
    padding: 0;
    text-align: left;
}}
[data-testid="stMetricLabel"] p {{
    font-family: {t.FONT_BODY};
    font-size: 0.72rem;
    font-weight: 500;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: {t.INK_SOFT};
}}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] p {{
    font-family: {t.FONT_MONO};
    font-size: 1.85rem;
    font-weight: 500;
    line-height: 1.25;
    letter-spacing: -0.02em;
    color: {t.INK};
    {FIGURES}
}}
[data-testid="stMetricDelta"] {{            /* the benchmark figure: quiet, no pill */
    background: transparent !important;
    padding: 0;
    border-radius: 0;
    font-family: {t.FONT_MONO};
    font-size: 0.76rem;
    font-weight: 400;
    color: {t.INK_SOFT} !important;
    {FIGURES}
}}
[data-testid="stMetricDelta"] svg {{ display: none; }}
[data-testid="stMetricDelta"] p {{ font-size: inherit; font-family: inherit; color: inherit; }}
/* the note under the strip belongs to it */
[data-testid="stLayoutWrapper"]:has([data-testid="stMetric"]) + [data-testid="stElementContainer"]:has([data-testid="stCaptionContainer"]) {{
    margin-top: -0.45rem;
}}

/* ------------------------------------------ 3b. Toggle above the first chart */
[data-testid="stMain"] [data-testid="stCheckbox"] [data-testid="stWidgetLabel"] p {{
    font-size: 0.8rem;
    color: {t.INK};
}}
[data-testid="stMain"] [data-testid="stElementContainer"]:has([data-testid="stCheckbox"]) {{
    margin-bottom: -0.5rem;               /* sits on the chart it controls */
}}

/* -------------------------------------------------- 3c. Charts (Vega-Lite) */
/* The charts end with {CHART_BLANK} of empty space; pull the next element up so that
   every section gap is the same. */
[data-testid="stMain"] [data-testid="stElementContainer"]:has([data-testid="stVegaLiteChart"]) {{
    margin-bottom: -{CHART_BLANK};
}}
[data-testid="stElementToolbar"] > div {{   /* hover toolbar of a chart: flat, no shadow */
    background: {t.PAPER};
    border: 1px solid {t.RULE};
    border-radius: {RADIUS};
    box-shadow: none;
}}
#vg-tooltip-element.vg-tooltip {{
    background: {t.PAPER} !important;
    opacity: 1 !important;
    border: 1px solid {t.RULE} !important;
    border-radius: {RADIUS} !important;
    box-shadow: none !important;
    padding: 0.45rem 0.6rem !important;
    font-family: {t.FONT_BODY} !important;
    font-size: 12px !important;
    line-height: 1.45 !important;
    color: {t.INK} !important;
}}
#vg-tooltip-element.vg-tooltip h2 {{
    font-family: {t.FONT_BODY} !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    color: {t.INK} !important;
}}
#vg-tooltip-element.vg-tooltip td.key {{
    color: {t.INK_SOFT} !important;
    font-family: {t.FONT_BODY} !important;
    font-weight: 400 !important;
}}
#vg-tooltip-element.vg-tooltip td.value {{
    color: {t.INK} !important;
    font-family: {t.FONT_MONO} !important;
    {FIGURES}
}}

/* --------------------------------------------- 4. Status strip (alerts) */
[data-testid="stAlertContainer"] {{
    background: {t.SIDEBAR};
    color: {t.INK};
    border: 0;
    border-left: 3px solid {t.INK_SOFT};
    border-radius: 0;
    padding: 0.5rem 0.9rem;
    min-height: 0;
}}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{
    background: {t.ACCENT_TINT};
    border-left-color: {t.ACCENT};
}}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{
    border-left-color: {t.NEGATIVE};
}}
[data-testid="stAlertContainer"] [data-testid="stMarkdownContainer"] {{
    width: 100% !important;
}}
[data-testid="stAlertContainer"] p {{
    font-size: 0.84rem;
    line-height: 1.5;
    color: {t.INK};
}}
[data-testid="stAlertContainer"] div:has(> span > [data-testid="stAlertDynamicIcon"]) {{
    display: none;                        /* the rule carries the meaning, not an icon */
}}

/* ------------------------------------------------------------ 5. Captions */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
    color: {t.INK_SOFT};
    font-size: 0.8rem;
    line-height: 1.55;
    opacity: 1;                           /* the token is the colour; no extra fade */
}}
[data-testid="stCaptionContainer"] {{ max-width: 95ch; }}

/* ------------------------------------------------------------ 6. Expander */
[data-testid="stExpander"] {{ margin-top: 3.55rem; }}    /* same gap as before a section rule */
[data-testid="stExpander"] details {{
    background: transparent;
    border: 0;
    border-top: 1px solid {t.INK};
    border-bottom: 1px solid {t.RULE};
    border-radius: 0;
}}
[data-testid="stExpander"] summary {{
    padding: 0.8rem 0;
    border-radius: 0;
    color: {t.INK};
    background: transparent !important;   /* no grey slab when open or hovered */
}}
[data-testid="stExpander"] summary:hover {{ color: {t.ACCENT}; }}
[data-testid="stExpander"] summary p {{
    font-family: {t.FONT_DISPLAY};
    font-size: 1.2rem;
    font-weight: 500;
}}
/* one disclosure marker only: hide the built-in chevron / icon, keep the +/- on the right */
[data-testid="stExpander"] summary [data-testid="stIconMaterial"],
[data-testid="stExpander"] summary [data-testid="stExpanderIcon"],
[data-testid="stExpander"] summary [data-testid="stExpanderToggleIcon"],
[data-testid="stExpander"] summary svg,
[data-testid="stExpander"] summary > span > span:has([data-testid="stIconMaterial"], [data-testid="stExpanderIcon"], svg) {{
    display: none !important;
}}
[data-testid="stExpander"] summary > span {{ width: 100%; gap: 0; padding: 0; margin: 0; }}
[data-testid="stExpander"] summary::after {{
    content: "+";
    margin-left: auto;
    font-family: {t.FONT_MONO};
    font-size: 1.1rem;
    line-height: 1;
    color: {t.INK_SOFT};
}}
[data-testid="stExpander"] details[open] > summary::after {{ content: "\\2212"; }}
[data-testid="stExpanderDetails"] {{
    padding: 0.25rem 0 1.1rem;
}}
[data-testid="stExpanderDetails"] [data-testid="stMarkdownContainer"] {{
    max-width: 80ch;
}}
[data-testid="stExpanderDetails"] p {{
    font-size: 0.92rem;
    line-height: 1.62;
    color: {t.INK};
}}
[data-testid="stExpanderDetails"] code {{
    font-family: {t.FONT_MONO};
    font-size: 0.86em;
    background: {t.SIDEBAR};
    border-radius: {RADIUS};
    padding: 0.05em 0.3em;
}}

/* ----------------------------------------------- 7. Download (ink button) */
[data-testid="stDownloadButton"] button {{
    background: {t.INK};
    color: {t.PAPER};
    border: 1px solid {t.INK};
    border-radius: {RADIUS};
    box-shadow: none;
    padding: 0.5rem 1.1rem;
    transition: background-color 120ms ease, color 120ms ease;
}}
[data-testid="stDownloadButton"] button p {{
    font-size: 0.86rem;
    font-weight: 500;
    letter-spacing: 0.01em;
}}
[data-testid="stDownloadButton"] button:focus,
[data-testid="stDownloadButton"] button:focus-visible {{
    background: {t.INK};
    color: {t.PAPER};
    border-color: {t.INK};
}}
[data-testid="stDownloadButton"] button:hover,
[data-testid="stDownloadButton"] button:focus:hover,
[data-testid="stDownloadButton"] button:active {{
    background: {t.PAPER};
    color: {t.INK};
    border-color: {t.INK};
}}

/* ------------------------------------------------- 9. Keyboard focus ring */
.stApp button:focus-visible,
.stApp a:focus-visible,
.stApp summary:focus-visible,
.stApp [data-rac][data-focus-visible] {{   /* slider thumb, radio, checkbox (react-aria) */
    outline: 2px solid {t.ACCENT} !important;
    outline-offset: 2px;
    box-shadow: none !important;
}}
[data-testid="stDownloadButton"] button:focus-visible {{ outline-offset: 3px; }}

/* ---------------------------------------------------------- 10. Small screens */
@media (max-width: 900px) {{
    [data-testid="stMainBlockContainer"] {{ padding: 3.75rem 1.5rem 3rem; }}
    /* KPI strip: 2 x 2, with a hairline between the two rows */
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {{ flex-wrap: wrap; }}
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"] {{
        flex: 0 0 50%;
        width: 50%;
        min-width: 50%;
        max-width: 50%;
    }}
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"]:nth-child(odd) {{
        padding-left: 0;
        border-left: 0;
    }}
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"]:nth-child(n+3) {{
        border-top: 1px solid {t.RULE};
    }}
}}
@media (max-width: 480px) {{
    [data-testid="stMainBlockContainer"] {{ padding: 3.75rem 1rem 2.5rem; }}
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] p {{ font-size: 1.4rem; }}
    [data-testid="stMetricDelta"] {{ font-size: 0.72rem; }}
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"] {{ padding-right: 0.6rem; }}
    [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"]:nth-child(even) {{ padding-left: 0.8rem; }}
    [data-testid="stMetricDelta"] p {{ white-space: normal; }}
    [data-testid="stDownloadButton"], [data-testid="stDownloadButton"] button {{ width: 100%; }}
}}
@media (prefers-reduced-motion: reduce) {{
    .stApp * {{ transition-duration: 0.01ms !important; }}
}}
"""


def apply_theme() -> None:
    """Inject the global stylesheet. Call once, right after st.set_page_config."""
    st.html(f"<style>{_css()}</style>")
