"""Custom HTML components. Every function returns an HTML string for st.html().

The look is a printed fund factsheet: hairline rules instead of boxes, a serif display
face for titles, tabular mono numerals, and one accent that always means "the trend
strategy". All colours and font stacks come from ui.tokens.
"""

from __future__ import annotations

import math
from html import escape

import pandas as pd

from ui.tokens import (ACCENT, ACCENT_TEXT, ACCENT_TINT, FONT_BODY, FONT_DISPLAY, FONT_MONO,
                       GROSS, INK, INK_FAINT, INK_SOFT, PAPER, RULE, SERIES_COLORS)

GAUGE_LIMIT = 0.10          # the gauge is clamped at +/- 10 % around the moving average
MINUS = "\u2212"            # true minus sign
NNBSP = "\u202f"            # narrow no-break space before "%"


def _mix(a: str, b: str, share_a: float) -> str:
    """Blend two #rrggbb colours; `share_a` is the weight of the first one."""
    ca, cb = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x * share_a + y * (1 - share_a)):02x}" for x, y in zip(ca, cb))


# Row separator on the tinted highlight row (RULE would disappear on the tint).
TINT_RULE = _mix(ACCENT, ACCENT_TINT, 0.22)


def _rgb(colour: str) -> tuple[int, ...]:
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def _rgba(colour: str, alpha: float) -> str:
    return "rgba({}, {}, {}, {})".format(*_rgb(colour), alpha)


def _layer(target: str, base: str, alpha: float) -> str:
    """Translucent colour that looks exactly like `target` when painted over `base`."""
    channels = (min(255, max(0, round((t - b * (1 - alpha)) / alpha)))
                for t, b in zip(_rgb(target), _rgb(base)))
    return "rgba({}, {}, {}, {})".format(*channels, alpha)


# The highlight row's number cells are translucent so that the scroll cue painted on the
# table wrapper stays visible behind them; on PAPER they look exactly like ACCENT_TINT.
TINT_LAYER = _layer(ACCENT_TINT, PAPER, 0.6)


def _pct(value: float, digits: int, signed: bool = False) -> str:
    """Percent with the page's conventions: true minus sign, narrow no-break space."""
    text = f"{value * 100:{'+' if signed else ''}.{digits}f}".replace("-", MINUS)
    return f"{text}{NNBSP}%"


def css() -> str:
    """<style> block for all components in this module (classes prefixed `taa-`)."""
    return f"""<style>
/* ---------- shared ---------------------------------------------------------- */
.taa, .taa * {{ box-sizing: border-box; }}
.taa {{
  font-family: {FONT_BODY}; color: {INK}; font-size: 1rem; line-height: 1.5;
  text-align: left; overflow-wrap: break-word; container-type: inline-size;
}}
.taa p, .taa h1, .taa h2, .taa dl, .taa dt, .taa dd, .taa ul, .taa li, .taa table,
.taa caption, .taa th, .taa td {{
  margin: 0; padding: 0; border: 0; background: none; letter-spacing: normal;
}}
.taa .taa-label {{
  font-family: {FONT_BODY}; font-size: 0.75rem; font-weight: 500; line-height: 1.4;
  letter-spacing: 0.08em; text-transform: uppercase; color: {INK_SOFT};
}}
.taa .taa-num {{ font-family: {FONT_MONO}; font-variant-numeric: tabular-nums; }}
.taa .taa-sr {{
  position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden;
  clip: rect(0 0 0 0); clip-path: inset(50%); white-space: nowrap; border: 0;
}}

/* ---------- 1. masthead ----------------------------------------------------- */
.taa.taa-masthead {{ border-top: 2px solid {INK}; padding: 0.85rem 0 0.5rem; }}
.taa .taa-masthead-kicker {{ margin-bottom: 1.1rem; }}
.taa h1.taa-title {{
  font-family: {FONT_DISPLAY}; font-weight: 500; color: {INK};
  font-size: clamp(2.1rem, 1.3rem + 3.2cqi, 3.2rem); line-height: 1.06;
  letter-spacing: -0.012em; max-width: 22ch; text-wrap: balance;
}}
.taa .taa-masthead-body {{
  display: grid; grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr);
  column-gap: clamp(2rem, 5cqi, 4.5rem); row-gap: 1.75rem; align-items: start;
  margin-top: 1.6rem;
}}
.taa p.taa-lede {{
  font-size: 1.0625rem; line-height: 1.6; color: {INK_SOFT}; max-width: 62ch;
  text-wrap: pretty;
}}
.taa p.taa-lede strong {{ color: {INK}; font-weight: 600; }}
.taa .taa-facts-title {{ padding-bottom: 0.45rem; border-bottom: 1.5px solid {INK}; color: {INK}; }}
.taa .taa-fact {{
  display: grid; grid-template-columns: 7.5rem minmax(0, 1fr); column-gap: 1rem;
  align-items: baseline; padding: 0.5rem 0; border-bottom: 1px solid {RULE};
}}
.taa dd.taa-fact-value {{ font-size: 0.9375rem; line-height: 1.4; color: {INK}; }}
@container (max-width: 900px) {{
  .taa .taa-masthead-body {{ grid-template-columns: minmax(0, 1fr); }}
  .taa .taa-facts {{ max-width: 34rem; }}
}}
@container (max-width: 420px) {{
  .taa .taa-fact {{ grid-template-columns: 6.75rem minmax(0, 1fr); column-gap: 0.75rem; }}
}}

/* ---------- 2. takeaway ----------------------------------------------------- */
.taa.taa-takeaway {{
  border-left: 3px solid {ACCENT}; padding: 0.15rem 0 0.25rem 1.25rem;
  margin: 0.75rem 0 0.5rem; max-width: 900px;
}}
.taa p.taa-takeaway-headline {{
  font-family: {FONT_DISPLAY}; font-weight: 500; color: {INK};
  font-size: clamp(1.45rem, 1.2rem + 1.1cqi, 1.7rem); line-height: 1.22;
  letter-spacing: -0.006em; max-width: 38ch; text-wrap: balance;
}}
.taa p.taa-takeaway-detail {{
  margin-top: 0.6rem; font-size: 0.9375rem; line-height: 1.55; color: {INK_SOFT};
  max-width: 68ch; text-wrap: pretty;
}}

/* ---------- 3. section heading ---------------------------------------------- */
.taa.taa-section {{ margin-top: 3.5rem; padding-top: 0.9rem; border-top: 1px solid {INK}; }}
.taa .taa-section-head {{ display: flex; align-items: baseline; column-gap: 0.85rem; }}
.taa .taa-section-kicker {{
  flex: none; font-family: {FONT_MONO}; font-variant-numeric: tabular-nums;
  font-size: 0.8125rem; font-weight: 500; letter-spacing: 0.04em; color: {ACCENT_TEXT};
}}
.taa h2.taa-section-title {{
  font-family: {FONT_DISPLAY}; font-weight: 500; font-size: 1.375rem; line-height: 1.22;
  letter-spacing: -0.004em; color: {INK}; text-wrap: balance;
}}
.taa p.taa-section-note {{
  margin-top: 0.4rem; font-size: 0.875rem; line-height: 1.5; color: {INK_SOFT};
  max-width: 95ch; text-wrap: pretty;
}}

/* ---------- 4. performance table -------------------------------------------- */
/* Scroll cue: a soft right-edge fade (fixed to the wrapper) that is covered by a PAPER
   patch travelling with the content, so it shows only while columns are hidden. */
.taa .taa-table-scroll {{
  overflow-x: auto; max-width: 100%;
  background:
    linear-gradient(to left, {PAPER} 45%, {_rgba(PAPER, 0)}) right center / 3.5rem 100% no-repeat local,
    linear-gradient(to left, {_rgba(INK, 0.16)}, {_rgba(INK, 0)}) right center / 1.5rem 100% no-repeat scroll;
}}
.taa table.taa-table {{
  width: 100%; min-width: 54rem; border-collapse: separate; border-spacing: 0;
  font-size: 0.9375rem; line-height: 1.35; color: {INK};
}}
.taa .taa-table th, .taa .taa-table td {{
  padding: 0.62rem 0 0.62rem 1.1rem; text-align: right; vertical-align: baseline;
  white-space: nowrap; font-weight: 400; border-bottom: 1px solid {RULE};
}}
.taa .taa-table thead th {{
  padding-top: 0.2rem; padding-bottom: 0.5rem; vertical-align: bottom; white-space: normal;
  border-bottom: 1.5px solid {INK};
}}
.taa .taa-table td:last-child, .taa .taa-table thead th:last-child {{ padding-right: 0.75rem; }}
.taa .taa-table th.taa-col-name {{
  position: sticky; left: 0; z-index: 1; text-align: left; padding-left: 0.75rem;
  padding-right: 0.5rem; white-space: nowrap; background: {PAPER};
}}
.taa .taa-table tbody th.taa-col-name {{ padding-left: 1.85rem; }}
.taa .taa-table td.taa-cell {{ font-family: {FONT_MONO}; font-variant-numeric: tabular-nums; }}
.taa .taa-table thead th:not(.taa-col-name) {{ width: 10.5%; }}
.taa .taa-table td.taa-cell-missing {{ color: {INK_FAINT}; }}
.taa .taa-swatch {{
  display: inline-block; width: 0.5rem; height: 0.5rem; margin: 0 0.6rem 0 -1.1rem;
  vertical-align: 0.06em; background: {INK_FAINT};
}}
.taa .taa-row-tag {{ margin-left: 0.6rem; font-size: 0.6875rem; }}
.taa .taa-table tr.taa-row-highlight td {{
  background: {TINT_LAYER}; border-bottom-color: {TINT_RULE};
}}
.taa .taa-table tr.taa-row-highlight th.taa-col-name {{
  background: {ACCENT_TINT}; border-bottom-color: {TINT_RULE};
  font-weight: 600; box-shadow: inset 3px 0 0 {ACCENT};
}}
.taa .taa-table tr.taa-row-highlight td.taa-cell {{ font-weight: 500; }}
.taa .taa-table tr.taa-row-joined th.taa-col-name, .taa .taa-table tr.taa-row-joined td {{
  border-bottom-color: transparent;
}}
.taa .taa-table tr.taa-row-sub th.taa-col-name {{ color: {INK_SOFT}; padding-left: 2.85rem; }}
.taa .taa-table tr.taa-row-sub td.taa-cell {{ color: {INK_SOFT}; }}
.taa .taa-table tr.taa-row-sub td.taa-cell-missing {{ color: {INK_FAINT}; }}
.taa .taa-table tbody tr:last-child th.taa-col-name, .taa .taa-table tbody tr:last-child td {{
  border-bottom-color: {INK};
}}
.taa p.taa-table-hint {{
  display: none; margin-top: 0.5rem; font-size: 0.8125rem; line-height: 1.45; color: {INK_SOFT};
}}
/* 54rem = the table's min-width: below it the table scrolls inside its wrapper */
@container (max-width: 54rem) {{
  .taa p.taa-table-hint {{ display: block; }}
  .taa .taa-table th.taa-col-name {{ box-shadow: inset -1px 0 0 {RULE}; }}
  .taa .taa-table tr.taa-row-highlight th.taa-col-name {{
    box-shadow: inset 3px 0 0 {ACCENT}, inset -1px 0 0 {TINT_RULE};
  }}
}}
@container (max-width: 640px) {{
  .taa table.taa-table {{ font-size: 0.875rem; }}
  .taa .taa-table th.taa-col-name {{ white-space: normal; min-width: 9.5rem; max-width: 11rem; }}
  .taa .taa-table tr.taa-row-sub th.taa-col-name {{ padding-left: 2.6rem; }}
  .taa .taa-row-tag {{ display: block; margin: 0.1rem 0 0; }}
}}

/* ---------- 5. signal cards ------------------------------------------------- */
.taa ul.taa-signals {{
  list-style: none; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr));
}}
.taa li.taa-signal {{
  list-style: none; min-width: 0; padding: 0.7rem 1.1rem 0.2rem;
  border-top: 2px solid {RULE}; border-left: 1px solid {RULE};
}}
.taa li.taa-signal-in {{ border-top-color: {ACCENT}; }}
.taa li.taa-signal:first-child {{ padding-left: 0; border-left-color: transparent; }}
.taa .taa-signal-ticker {{
  font-family: {FONT_MONO}; font-weight: 600; font-size: 1.0625rem; line-height: 1.3;
  color: {INK};
}}
.taa .taa-signal-name {{ font-size: 0.8125rem; line-height: 1.35; color: {INK_SOFT}; }}
.taa .taa-signal-state {{
  margin-top: 0.6rem; font-size: 0.875rem; line-height: 1.35; font-weight: 500;
  color: {INK_SOFT};
}}
.taa .taa-signal-in .taa-signal-state {{ color: {ACCENT_TEXT}; font-weight: 600; }}
.taa .taa-signal-meter {{ margin-top: 0.8rem; }}
.taa .taa-signal-gap {{
  display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 0.5rem;
}}
.taa .taa-signal-gap-value {{
  font-family: {FONT_MONO}; font-variant-numeric: tabular-nums; font-size: 0.875rem;
  color: {INK};
}}
.taa .taa-signal-gap-caption {{ font-size: 0.75rem; color: {INK_SOFT}; }}
.taa .taa-gauge {{ position: relative; height: 1rem; margin-top: 0.35rem; }}
.taa .taa-gauge-track {{
  position: absolute; left: 0; right: 0; top: 50%; height: 1px; background: {INK_FAINT};
}}
.taa .taa-gauge-bar {{
  position: absolute; top: 0.25rem; height: 0.5rem; min-width: 4px; background: {INK_FAINT};
}}
.taa .taa-gauge-bar-up {{ left: 50%; background: {ACCENT}; }}
.taa .taa-gauge-bar-down {{ right: 50%; }}
.taa .taa-gauge-tick {{
  position: absolute; left: calc(50% - 1px); top: 0; bottom: 0; width: 2px; background: {INK};
}}
.taa .taa-gauge-scale {{
  display: flex; justify-content: space-between; margin-top: 0.15rem;
  font-family: {FONT_MONO}; font-variant-numeric: tabular-nums; font-size: 0.6875rem;
  line-height: 1.3; color: {INK_SOFT};
}}
/* narrow: one row per asset - identity and state on the left, gauge on the right */
@container (max-width: 860px) {{
  .taa ul.taa-signals {{ grid-template-columns: minmax(0, 1fr); }}
  .taa li.taa-signal, .taa li.taa-signal:first-child {{
    display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
    column-gap: 1.25rem; align-items: center; padding: 0.65rem 0 0.8rem; border-left: 0;
  }}
  .taa .taa-signal-state {{ margin-top: 0.3rem; }}
  .taa .taa-signal-meter {{ margin-top: 0; }}
}}

/* ---------- 6. footer ------------------------------------------------------- */
.taa.taa-footer {{ margin-top: 3.5rem; padding: 0.9rem 0 1.5rem; border-top: 1px solid {RULE}; }}
.taa p.taa-footer-text {{
  font-size: 0.8125rem; line-height: 1.55; color: {INK_SOFT}; max-width: 95ch;
  text-wrap: pretty;
}}
</style>"""


def masthead(kicker: str, title: str, lede: str, facts: list[tuple[str, str]]) -> str:
    """Page header: small kicker line, display title, lede paragraph, key facts."""
    rows = "".join(
        f'<div class="taa-fact"><dt class="taa-label taa-fact-label">{escape(str(k))}</dt>'
        f'<dd class="taa-fact-value">{escape(str(v))}</dd></div>'
        for k, v in facts
    )
    facts_html = (
        '<div class="taa-facts"><p class="taa-label taa-facts-title" id="taa-facts-title">'
        f'Key facts</p><dl class="taa-facts-list" aria-labelledby="taa-facts-title">{rows}</dl>'
        '</div>'
    ) if facts else ""
    return (
        '<header class="taa taa-masthead">'
        f'<p class="taa-label taa-masthead-kicker">{escape(kicker)}</p>'
        f'<h1 class="taa-title">{escape(title)}</h1>'
        f'<div class="taa-masthead-body"><p class="taa-lede">{lede}</p>{facts_html}</div>'
        '</header>'
    )


def takeaway(headline: str, detail: str) -> str:
    """The one-sentence result of the current scenario, with a supporting line."""
    detail_html = f'<p class="taa-takeaway-detail">{escape(detail)}</p>' if detail else ""
    return (
        '<div class="taa taa-takeaway" role="note" aria-label="Key result">'
        f'<p class="taa-takeaway-headline">{escape(headline)}</p>{detail_html}</div>'
    )


def section(kicker: str, title: str, note: str = "") -> str:
    """Section heading: numbered kicker, title and optional one-line note."""
    kicker_html = f'<span class="taa-section-kicker">{escape(kicker)}</span>' if kicker else ""
    note_html = f'<p class="taa-section-note">{escape(note)}</p>' if note else ""
    return (
        '<div class="taa taa-section"><div class="taa-section-head">'
        f'{kicker_html}<h2 class="taa-section-title">{escape(title)}</h2></div>'
        f'{note_html}</div>'
    )


def performance_table(table: pd.DataFrame, highlight: str, benchmark: str) -> str:
    """Performance table. `table` holds preformatted strings; index = portfolio names.

    `highlight` is the row to emphasise (the strategy), `benchmark` the row that is
    the regression benchmark (its alpha / beta / IR cells are "–").
    """
    head = "".join(f'<th scope="col" class="taa-label">{escape(str(c))}</th>'
                   for c in table.columns)
    body = ""
    names = [str(n) for n in table.index]
    for position, (name, row) in enumerate(zip(names, table.itertuples(index=False))):
        classes = []
        if name == highlight:
            classes.append("taa-row-highlight")
        if name == GROSS:
            classes.append("taa-row-sub")
        if name == highlight and position + 1 < len(names) and names[position + 1] == GROSS:
            classes.append("taa-row-joined")       # no rule between the strategy and its gross row
        colour = SERIES_COLORS.get(name)
        swatch = (f'<span class="taa-swatch" style="background:{colour}" aria-hidden="true">'
                  '</span>') if colour else ""
        tag = ('<span class="taa-label taa-row-tag">benchmark</span>'
               if name == benchmark else "")
        cells = ""
        for value in row:
            text = str(value).strip()
            missing = " taa-cell-missing" if text in {"–", "-", "—", ""} else ""
            cells += f'<td class="taa-cell{missing}">{escape(text) or "–"}</td>'
        row_class = f' class="{" ".join(classes)}"' if classes else ""
        body += (f'<tr{row_class}><th scope="row" class="taa-col-name">{swatch}'
                 f'{escape(name)}{tag}</th>{cells}</tr>')
    caption = (f"Performance measures by portfolio. Highlighted row: {highlight}. "
               f"Alpha, beta and information ratio are measured against {benchmark}.")
    hidden = [str(c).split(" (")[0].lower() for c in table.columns[3:]]
    hint = ""
    if hidden:
        listed = hidden[0] if len(hidden) == 1 else f'{", ".join(hidden[:-1])} and {hidden[-1]}'
        hint = f'<p class="taa-table-hint">Scroll sideways for {escape(listed)}.</p>'
    return (
        '<div class="taa taa-table-wrap"><div class="taa-table-scroll" role="region" '
        'aria-label="Performance measures" tabindex="0">'
        f'<table class="taa-table"><caption class="taa-sr">{escape(caption)}</caption>'
        '<thead><tr><th scope="col" class="taa-label taa-col-name">Portfolio</th>'
        f'{head}</tr></thead><tbody>{body}</tbody></table></div>{hint}</div>'
    )


def signal_cards(cards: list[dict]) -> str:
    """Current positioning, one card per asset.

    Each card: {"ticker": "SPY", "name": "US equities", "gap": 0.042 (price vs SMA),
    "invested": True, "weight": 0.2}
    """
    scale = (f'<div class="taa-gauge-scale" aria-hidden="true"><span>{_pct(-GAUGE_LIMIT, 0)}</span>'
             f'<span>{_pct(GAUGE_LIMIT, 0, signed=True)}</span></div>')
    items = ""
    for c in cards:
        invested = bool(c["invested"])
        state = "Invested" if invested else "In cash"
        gap = float(c["gap"])
        if math.isnan(gap):
            bar, gap_text = "", "–"
        else:
            width = min(abs(gap), GAUGE_LIMIT) / GAUGE_LIMIT * 50      # % of the track
            side = "up" if gap >= 0 else "down"
            bar = f'<span class="taa-gauge-bar taa-gauge-bar-{side}" style="width:{width:.1f}%"></span>'
            gap_text = _pct(gap, 1, signed=True)
        items += (
            f'<li class="taa-signal taa-signal-{"in" if invested else "out"}">'
            '<div class="taa-signal-id">'
            f'<div class="taa-signal-ticker">{escape(str(c["ticker"]))}</div>'
            f'<div class="taa-signal-name">{escape(str(c["name"]))}</div>'
            f'<div class="taa-signal-state">{state} · '
            f'<span class="taa-num">{_pct(float(c["weight"]), 0)}</span></div></div>'
            '<div class="taa-signal-meter">'
            f'<div class="taa-signal-gap"><span class="taa-signal-gap-value">{gap_text}</span>'
            '<span class="taa-signal-gap-caption">vs average</span></div>'
            f'<div class="taa-gauge" aria-hidden="true"><span class="taa-gauge-track"></span>{bar}'
            f'<span class="taa-gauge-tick"></span></div>{scale}</div>'
            '</li>'
        )
    return f'<div class="taa taa-signals-wrap"><ul class="taa-signals">{items}</ul></div>'


def footer(text: str) -> str:
    """Closing disclaimer line."""
    # a <div>, not <footer>: the theme hides Streamlit's own bare <footer> element
    return ('<div class="taa taa-footer" role="contentinfo">'
            f'<p class="taa-footer-text">{escape(text)}</p></div>')
