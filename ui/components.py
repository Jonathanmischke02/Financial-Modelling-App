"""Custom HTML components. Every function returns an HTML string for st.html().

The look is a neo-broker app: white cards, large tabular figures, pills and small bars.
All colours and fonts come from ui.tokens. Nothing in here calculates a financial number;
the functions receive finished values and formatted strings.
"""

from __future__ import annotations

import math
from html import escape

import pandas as pd

from ui import tokens as t

MINUS = "−"            # true minus sign
NNBSP = " "            # narrow no-break space before "%"
GAUGE_LIMIT = 0.10          # the gauge is clamped at +/- 10 % around the moving average
FIGURES = "font-variant-numeric: tabular-nums lining-nums; font-feature-settings: 'tnum' 1, 'lnum' 1;"


def _pct(value: float, digits: int, signed: bool = False) -> str:
    text = f"{value * 100:{'+' if signed else ''}.{digits}f}".replace("-", MINUS)
    return f"{text}{NNBSP}%"


def css() -> str:
    """<style> block for all components in this module (classes prefixed `fx-`)."""
    return f"""<style>
.fx, .fx * {{ box-sizing: border-box; }}
.fx {{
  font-family: {t.FONT_BODY}; color: {t.INK}; font-size: 1rem; line-height: 1.45;
  text-align: left; container-type: inline-size;
}}
.fx p, .fx h1, .fx h2, .fx h3, .fx ul, .fx li, .fx table, .fx th, .fx td, .fx dl, .fx dt, .fx dd {{
  margin: 0; padding: 0; border: 0; background: none;
}}
.fx .fx-num {{ {FIGURES} }}
.fx .fx-dot {{
  display: inline-block; width: 0.6rem; height: 0.6rem; border-radius: 50%; flex: none;
}}

/* ---------- top bar --------------------------------------------------------- */
.fx.fx-topbar {{
  display: flex; align-items: center; justify-content: space-between; gap: 1rem;
  flex-wrap: wrap; padding: 0.25rem 0 0.5rem;
}}
.fx .fx-brand {{ display: flex; align-items: center; gap: 0.7rem; min-width: 0; }}
.fx h1.fx-brand-name {{ font-size: 1.0625rem; font-weight: 700; letter-spacing: -0.01em; line-height: 1.2; }}
.fx p.fx-brand-sub {{ font-size: 0.8125rem; color: {t.INK_SOFT}; line-height: 1.3; }}
.fx .fx-tags {{ display: flex; gap: 0.4rem; flex-wrap: wrap; }}
.fx .fx-tag {{
  font-size: 0.75rem; font-weight: 500; color: {t.INK_SOFT}; background: {t.SURFACE};
  border: 1px solid {t.LINE}; border-radius: 999px; padding: 0.2rem 0.7rem; white-space: nowrap;
}}

/* ---------- hero: the value of 1 ------------------------------------------- */
.fx.fx-hero {{ padding: 0.1rem 0 0.25rem; }}
.fx p.fx-hero-label {{ font-size: 0.875rem; font-weight: 500; color: {t.INK_SOFT}; }}
.fx .fx-hero-pills {{ display: flex; gap: 0.45rem; flex-wrap: wrap; margin-top: 0.6rem; }}
.fx p.fx-hero-value {{
  font-size: clamp(2.6rem, 2rem + 3cqi, 3.6rem); font-weight: 800; letter-spacing: -0.035em;
  line-height: 1.05; {FIGURES}
}}
.fx .fx-hero-unit {{ font-size: 0.45em; font-weight: 600; color: {t.INK_SOFT}; letter-spacing: 0; margin-right: 0.3rem; }}
.fx .fx-pill {{
  display: inline-flex; align-items: center; gap: 0.3rem; border-radius: 999px;
  padding: 0.22rem 0.7rem; font-size: 0.8125rem; font-weight: 600; white-space: nowrap; {FIGURES}
}}
.fx .fx-pill-pos {{ background: {t.POSITIVE_SOFT}; color: {t.POSITIVE}; }}
.fx .fx-pill-neg {{ background: {t.NEGATIVE_SOFT}; color: {t.NEGATIVE}; }}
.fx .fx-pill-flat {{ background: {t.CANVAS}; color: {t.INK_SOFT}; }}
.fx .fx-pill-accent {{ background: {t.ACCENT_SOFT}; color: {t.ACCENT_DARK}; }}
.fx p.fx-hero-sub {{ margin-top: 0.7rem; font-size: 0.9rem; color: {t.INK_SOFT}; max-width: 46ch; }}
.fx ul.fx-peers {{ list-style: none; margin-top: 1.1rem; border-top: 1px solid {t.LINE}; }}
.fx li.fx-peer {{
  list-style: none; display: flex; align-items: center; gap: 0.6rem; padding: 0.6rem 0;
  border-bottom: 1px solid {t.LINE}; font-size: 0.9rem;
}}
.fx .fx-peer-name {{ flex: 1; min-width: 0; color: {t.INK}; }}
.fx .fx-peer-note {{ color: {t.INK_FAINT}; font-size: 0.8125rem; }}
.fx .fx-peer-value {{ font-weight: 600; {FIGURES} }}
.fx li.fx-peer-main .fx-peer-name, .fx li.fx-peer-main .fx-peer-value {{ font-weight: 700; }}
.fx .fx-dash {{
  display: inline-block; width: 0.9rem; height: 0; flex: none; border-top: 2px dashed {t.BASELINE_COLOR};
}}

/* ---------- card heading ---------------------------------------------------- */
.fx.fx-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; flex-wrap: wrap; }}
.fx h2.fx-head-title {{ font-size: 1.0625rem; font-weight: 700; letter-spacing: -0.01em; line-height: 1.3; }}
.fx p.fx-head-note {{ margin-top: 0.2rem; font-size: 0.8438rem; color: {t.INK_SOFT}; max-width: 78ch; }}
.fx .fx-chips {{ display: flex; gap: 0.4rem; flex-wrap: wrap; }}
.fx .fx-chip {{
  display: inline-flex; gap: 0.4rem; align-items: baseline; background: {t.CANVAS};
  border-radius: 999px; padding: 0.25rem 0.75rem; font-size: 0.8125rem; color: {t.INK_SOFT};
  white-space: nowrap;
}}
.fx .fx-chip b {{ color: {t.INK}; font-weight: 700; {FIGURES} }}

/* ---------- what changed ---------------------------------------------------- */
.fx.fx-changes {{ display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }}
.fx .fx-change {{
  display: inline-flex; gap: 0.5rem; align-items: baseline; background: {t.SURFACE};
  border: 1px solid {t.ACCENT}; border-radius: 999px; padding: 0.3rem 0.85rem; font-size: 0.8438rem;
}}
.fx .fx-change b {{ color: {t.ACCENT_DARK}; font-weight: 700; {FIGURES} }}
.fx .fx-change s {{ color: {t.INK_FAINT}; {FIGURES} }}

/* ---------- comparison bars ------------------------------------------------- */
.fx .fx-compare {{ display: grid; gap: 1.15rem; margin-top: 1rem; }}
.fx .fx-compare-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 0.75rem; }}
.fx h3.fx-compare-title {{ font-size: 0.875rem; font-weight: 600; }}
.fx .fx-compare-hint {{ font-size: 0.75rem; color: {t.INK_FAINT}; }}
.fx .fx-bar-row {{
  display: grid; grid-template-columns: 8.4rem minmax(0, 1fr) 4.2rem; gap: 0.6rem;
  align-items: center; margin-top: 0.4rem; font-size: 0.8125rem;
}}
.fx .fx-bar-name {{ color: {t.INK_SOFT}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.fx .fx-bar-track {{ height: 0.6rem; border-radius: 999px; background: {t.CANVAS}; overflow: hidden; }}
.fx .fx-bar-fill {{ display: block; height: 100%; border-radius: 999px; min-width: 3px; transition: width 0.35s ease; }}
.fx .fx-bar-value {{ text-align: right; font-weight: 600; {FIGURES} }}
.fx .fx-bar-row-main .fx-bar-name, .fx .fx-bar-row-main .fx-bar-value {{ color: {t.INK}; font-weight: 700; }}

/* ---------- table of all measures ------------------------------------------ */
.fx .fx-table-scroll {{ overflow-x: auto; margin-top: 0.75rem; }}
.fx table.fx-table {{ width: 100%; min-width: 34rem; border-collapse: collapse; font-size: 0.9rem; }}
.fx .fx-table th, .fx .fx-table td {{
  padding: 0.6rem 0.75rem; text-align: right; white-space: nowrap; border-bottom: 1px solid {t.LINE};
}}
.fx .fx-table thead th {{ font-size: 0.8125rem; font-weight: 600; color: {t.INK_SOFT}; border-bottom-color: {t.GREY}; }}
.fx .fx-table th.fx-row-name {{ text-align: left; font-weight: 500; color: {t.INK}; padding-left: 0; }}
.fx .fx-table td {{ {FIGURES} }}
.fx .fx-table .fx-col-main {{ background: {t.ACCENT_SOFT}; font-weight: 700; color: {t.ACCENT_DARK}; }}
.fx .fx-table thead .fx-col-main {{ border-radius: 10px 10px 0 0; }}
.fx .fx-table tbody tr:last-child th, .fx .fx-table tbody tr:last-child td {{ border-bottom: 0; }}
.fx .fx-th-dot {{ margin-right: 0.4rem; }}
.fx sup.fx-mark {{ font-size: 0.7em; font-weight: 600; color: {t.ACCENT}; margin-left: 0.15rem; vertical-align: super; line-height: 0; }}
.fx ol.fx-footnotes {{ list-style: none; margin: 0.9rem 0 0; padding: 0; display: grid; gap: 0.2rem; }}
.fx ol.fx-footnotes li {{ list-style: none; font-size: 0.8125rem; color: {t.INK_SOFT}; margin: 0; padding: 0; }}
.fx ol.fx-footnotes sup.fx-mark {{ margin: 0 0.25rem 0 0; }}

/* ---------- positions ------------------------------------------------------- */
.fx ul.fx-positions {{
  list-style: none; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0.75rem;
  margin-top: 1rem;
}}
.fx li.fx-position {{
  list-style: none; border: 1px solid {t.LINE}; border-radius: 14px; padding: 0.85rem 0.9rem 0.8rem;
  min-width: 0;
}}
.fx li.fx-position-in {{ border-color: {t.ACCENT}; background: {t.ACCENT_SOFT}; }}
.fx .fx-position-top {{ display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; }}
.fx .fx-ticker {{ font-family: {t.FONT_MONO}; font-weight: 600; font-size: 1rem; }}
.fx .fx-position-name {{ font-size: 0.8125rem; color: {t.INK_SOFT}; margin-top: 0.1rem; min-height: 2.3em; }}
.fx .fx-position-weight {{ font-size: 1.5rem; font-weight: 700; letter-spacing: -0.02em; margin-top: 0.35rem; {FIGURES} }}
.fx .fx-gauge {{ position: relative; height: 0.5rem; border-radius: 999px; background: {t.CANVAS}; margin-top: 0.6rem; }}
.fx li.fx-position-in .fx-gauge {{ background: #FFFFFF; }}
.fx .fx-gauge-bar {{ position: absolute; top: 0; height: 100%; border-radius: 999px; min-width: 4px; }}
.fx .fx-gauge-up {{ left: 50%; background: {t.ACCENT}; }}
.fx .fx-gauge-down {{ right: 50%; background: {t.GREY}; }}
.fx .fx-gauge-mid {{ position: absolute; left: calc(50% - 1px); top: -3px; bottom: -3px; width: 2px; background: {t.INK}; border-radius: 1px; }}
.fx .fx-position-gap {{ margin-top: 0.45rem; font-size: 0.75rem; color: {t.INK_SOFT}; }}
.fx .fx-position-gap b {{ color: {t.INK}; font-weight: 600; {FIGURES} }}
@container (max-width: 900px) {{ .fx ul.fx-positions {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@container (max-width: 540px) {{ .fx ul.fx-positions {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}

/* ---------- sidebar brand, footer ------------------------------------------ */
.fx.fx-panel-title h2 {{ font-size: 1.125rem; font-weight: 700; letter-spacing: -0.01em; }}
.fx.fx-panel-title p {{ font-size: 0.8438rem; color: {t.INK_SOFT}; margin-top: 0.2rem; }}
.fx p.fx-panel-label {{
  font-size: 0.6875rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
  color: {t.INK_FAINT}; margin-top: 0.4rem;
}}
.fx.fx-footer {{ padding: 1.5rem 0 0; font-size: 0.8125rem; color: {t.INK_SOFT}; max-width: 90ch; }}
</style>"""


# ------------------------------------------------------------------------------
def topbar(name: str, subtitle: str, tags: list[str]) -> str:
    """App bar: name of the strategy and a few context tags."""
    tags_html = "".join(f'<span class="fx-tag">{escape(x)}</span>' for x in tags)
    return (
        '<header class="fx fx-topbar"><div class="fx-brand">'
        '<div>'
        f'<h1 class="fx-brand-name">{escape(name)}</h1>'
        f'<p class="fx-brand-sub">{escape(subtitle)}</p></div></div>'
        f'<div class="fx-tags">{tags_html}</div></header>'
    )


def panel_title(title: str, text: str) -> str:
    return f'<div class="fx fx-panel-title"><h2>{escape(title)}</h2><p>{escape(text)}</p></div>'


def panel_label(text: str) -> str:
    return f'<div class="fx"><p class="fx-panel-label">{escape(text)}</p></div>'


def pill(text: str, tone: str = "flat") -> str:
    """Small rounded label. tone: pos, neg, flat or accent."""
    return f'<span class="fx-pill fx-pill-{tone}">{escape(text)}</span>'


def hero(label: str, value: str, pills: list[tuple[str, str]], sub: str,
         peers: list[dict]) -> str:
    """The headline figure, like the balance of an account.

    `pills`: (text, tone). `peers`: rows below the figure, each
    {"name", "value", "color", "note" (optional), "main" (optional), "dashed" (optional)}.
    """
    pills_html = "".join(pill(text, tone) for text, tone in pills)
    rows = ""
    for p in peers:
        mark = ('<span class="fx-dash"></span>' if p.get("dashed") else
                f'<span class="fx-dot" style="background:{p["color"]}"></span>')
        note = f' <span class="fx-peer-note">{escape(p["note"])}</span>' if p.get("note") else ""
        rows += (f'<li class="fx-peer{" fx-peer-main" if p.get("main") else ""}">{mark}'
                 f'<span class="fx-peer-name">{escape(p["name"])}{note}</span>'
                 f'<span class="fx-peer-value">{escape(p["value"])}</span></li>')
    return (
        f'<div class="fx fx-hero"><p class="fx-hero-label">{escape(label)}</p>'
        f'<p class="fx-hero-value"><span class="fx-hero-unit">USD</span>{escape(value)}</p>'
        f'<div class="fx-hero-pills">{pills_html}</div>'
        f'<p class="fx-hero-sub">{escape(sub)}</p>'
        f'<ul class="fx-peers">{rows}</ul></div>'
    )


def head(title: str, note: str = "", chips: list[tuple[str, str]] | None = None) -> str:
    """Heading of a card: title, one-line note and optional figure chips on the right."""
    note_html = f'<p class="fx-head-note">{escape(note)}</p>' if note else ""
    chips_html = ""
    if chips:
        chips_html = '<div class="fx-chips">' + "".join(
            f'<span class="fx-chip">{escape(k)} <b>{escape(v)}</b></span>' for k, v in chips) + "</div>"
    return (f'<div class="fx fx-head"><div><h2 class="fx-head-title">{escape(title)}</h2>'
            f'{note_html}</div>{chips_html}</div>')


def changes(items: list[tuple[str, str, str]]) -> str:
    """What differs from the prospectus: (input, value now, prospectus value)."""
    chips = "".join(f'<span class="fx-change">{escape(k)} <b>{escape(new)}</b> <s>{escape(old)}</s></span>'
                    for k, new, old in items)
    return f'<div class="fx fx-changes">{chips}</div>'


def compare(groups: list[dict]) -> str:
    """Bars that compare the portfolios, one group per measure.

    Each group: {"title", "hint", "rows": [{"name", "color", "text", "share" (0-1), "main"}]}.
    """
    out = ""
    for g in groups:
        rows = ""
        for r in g["rows"]:
            width = max(0.0, min(1.0, float(r["share"]))) * 100
            rows += (f'<div class="fx-bar-row{" fx-bar-row-main" if r.get("main") else ""}">'
                     f'<span class="fx-bar-name">{escape(r["name"])}</span>'
                     f'<span class="fx-bar-track"><span class="fx-bar-fill" '
                     f'style="width:{width:.1f}%;background:{r["color"]}"></span></span>'
                     f'<span class="fx-bar-value">{escape(r["text"])}</span></div>')
        out += (f'<div><div class="fx-compare-head"><h3 class="fx-compare-title">{escape(g["title"])}</h3>'
                f'<span class="fx-compare-hint">{escape(g["hint"])}</span></div>{rows}</div>')
    return f'<div class="fx"><div class="fx-compare">{out}</div></div>'


def measures_table(table: pd.DataFrame, highlight: str, marks: dict[str, int] | None = None,
                   footnotes: list[str] | None = None) -> str:
    """All performance measures, laid out like Table 1 of the notebook: measures in rows,
    portfolios in columns. `table` holds preformatted strings.

    `marks`: row or column name -> number of its footnote. `footnotes`: the notes, in order.
    """
    marks = marks or {}

    def mark(name) -> str:
        return f'<sup class="fx-mark">{marks[str(name)]}</sup>' if str(name) in marks else ""

    head_cells = ""
    for col in table.columns:
        colour = t.SERIES_COLORS.get(str(col), t.INK_FAINT)
        cls = ' class="fx-col-main"' if col == highlight else ""
        head_cells += (f'<th scope="col"{cls}><span class="fx-dot fx-th-dot" '
                       f'style="background:{colour}"></span>{escape(str(col))}{mark(col)}</th>')
    body = ""
    for name, row in table.iterrows():
        cells = "".join(
            f'<td{" class=" + chr(34) + "fx-col-main" + chr(34) if col == highlight else ""}>'
            f'{escape(str(value))}</td>' for col, value in row.items())
        body += f'<tr><th scope="row" class="fx-row-name">{escape(str(name))}{mark(name)}</th>{cells}</tr>'
    notes = ""
    if footnotes:
        notes = '<ol class="fx-footnotes">' + "".join(
            f'<li><sup class="fx-mark">{i}</sup> {escape(text)}</li>'
            for i, text in enumerate(footnotes, start=1)) + "</ol>"
    return (
        '<div class="fx"><div class="fx-table-scroll" role="region" aria-label="Performance measures" '
        'tabindex="0"><table class="fx-table"><thead><tr><th scope="col" class="fx-row-name">Measure</th>'
        f'{head_cells}</tr></thead><tbody>{body}</tbody></table></div>{notes}</div>'
    )


def positions(cards: list[dict]) -> str:
    """Current positioning, one tile per asset.

    Each card: {"ticker", "name", "gap" (price vs moving average), "invested", "weight"}.
    """
    items = ""
    for c in cards:
        invested = bool(c["invested"])
        gap = float(c["gap"])
        if math.isnan(gap):
            bar, gap_text = "", "–"
        else:
            width = min(abs(gap), GAUGE_LIMIT) / GAUGE_LIMIT * 50
            bar = (f'<span class="fx-gauge-bar fx-gauge-{"up" if gap >= 0 else "down"}" '
                   f'style="width:{width:.1f}%"></span>')
            gap_text = _pct(gap, 1, signed=True)
        items += (
            f'<li class="fx-position fx-position-{"in" if invested else "out"}">'
            f'<div class="fx-position-top"><span class="fx-ticker">{escape(str(c["ticker"]))}</span>'
            f'{pill("Invested", "accent") if invested else pill("In cash", "flat")}</div>'
            f'<div class="fx-position-name">{escape(str(c["name"]))}</div>'
            f'<div class="fx-position-weight">{_pct(float(c["weight"]), 0)}</div>'
            f'<div class="fx-gauge" aria-hidden="true">{bar}<span class="fx-gauge-mid"></span></div>'
            f'<div class="fx-position-gap">Price <b>{gap_text}</b> vs its average</div></li>'
        )
    return f'<div class="fx"><ul class="fx-positions">{items}</ul></div>'


def footer(text: str) -> str:
    """Closing disclaimer line."""
    return f'<div class="fx fx-footer" role="contentinfo"><p>{escape(text)}</p></div>'
