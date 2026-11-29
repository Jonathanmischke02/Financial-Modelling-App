"""All charts (Altair). Functions take ready-made data and return a chart object.

Look: figures in a printed fund factsheet. Transparent background, hairline grid, the
trend strategy in the accent colour and drawn on top, series labelled directly instead
of in a legend. Nothing is calculated here beyond reshaping the data for display
(melting, picking the last or the lowest point for a label).

Responsive behaviour is done inside the chart with Vega expressions on the `width`
signal (the pixel width is not known in Python):
- wide plotting area: direct labels in a column to the right of the lines;
- narrow plotting area (phones, tablet with open sidebar): no label column, a one-line
  colour key above the plot instead.
"""

from __future__ import annotations

import math

import altair as alt
import pandas as pd

from ui import tokens as t

LOG_TICKS = [0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64]
LOG_TICKS_FINE = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2,
                  2.25, 2.5, 2.75, 3, 3.5, 4, 5, 6, 8]

# Heights (px of the plotting area)
H_CUMULATIVE, H_DRAWDOWN, H_ALLOCATION, H_CASH = 440, 300, 200, 150

# Direct labels: long names on wide charts, short ones in the key of narrow charts.
_NAMES = {t.STRATEGY: ("Trend strategy", "Trend"),
          t.EQUAL_WEIGHT: ("Equal weight", "Eq. wt"),
          t.SPY: ("SPY", "SPY")}
_WIDE = "width > 600"            # Vega expression: is the chart wide?
_LABEL_GAP = 10                  # px between the end of a line and its label
_LABEL_STEP = 17                 # minimum vertical distance between two labels (px)
_MONO_CHAR, _BODY_CHAR = 7.3, 6.5   # approximate advance widths at 12 px
_PAD_WIDE, _PAD_NARROW = 166, 8     # room right of the lines: label column / nothing
_Y_AXIS_WIDTH = 46               # fixed width of the y-axis labels, so plots line up
_KEY_ROOM = 26                   # px reserved above the plot for the key on narrow charts

# Allocation and cash chart are stacked and read as one figure: both use the same left
# gutter (row labels / y-axis labels) so that a month lines up vertically across both.
_GUTTER_WIDE, _GUTTER_NARROW = 200, 46
_GUTTER = f"({_WIDE} ? {_GUTTER_WIDE} : {_GUTTER_NARROW})"
_CAPTION_ROOM = 22               # px above the cash plot for its caption

# Market episodes shaded in the charts (label, first day, last day)
# Stress periods of the notebook (section 16). A month is dated by its first day and its
# point is the value at the END of that month, so each band starts at the point before
# the first month of the episode: Nov 2007 - Feb 2009, Feb - Mar 2020, Jan - Dec 2022.
_EPISODES = [("Financial crisis", "2007-10-01", "2009-02-01"),
             ("COVID crash", "2020-01-01", "2020-03-01"),
             ("Inflation shock", "2021-12-01", "2022-12-01")]

_MINUS, _NNBSP = "−", " "
# Axis ticks in the same style as every other percentage: true minus, narrow space, %
_PCT_AXIS = "replace(format(datum.value, '.0%'), '%', ' %')"


_Y_EXTENT = {"minExtent": _Y_AXIS_WIDTH, "maxExtent": _Y_AXIS_WIDTH}


def _expr(expression: str) -> alt.ExprRef:
    return alt.ExprRef(expr=expression)


def _when_wide(wide_value, narrow_value) -> alt.ExprRef:
    return _expr(f"{_WIDE} ? {wide_value} : {narrow_value}")


# --------------------------------------------------------------------------
# Shared pieces
# --------------------------------------------------------------------------
def _style(chart):
    """The shared look; set explicitly so that it also holds under Streamlit's theme."""
    return (
        chart.configure(background="transparent", font=t.FONT_BODY,
                        padding={"left": 2, "right": 2, "top": 8, "bottom": 2})
        .configure_view(stroke=None)
        .configure_axis(labelFont=t.FONT_MONO, labelFontSize=11, labelColor=t.INK_SOFT,
                        labelPadding=6, titleFont=t.FONT_BODY, titleFontSize=11,
                        titleFontWeight="normal", titleColor=t.INK_SOFT,
                        gridColor=t.GRID, gridWidth=1, gridOpacity=1, gridDash=[],
                        domainColor=t.INK_FAINT, domainWidth=1,
                        tickColor=t.INK_FAINT, tickWidth=1, tickSize=4)
        .configure_axisX(grid=False, domain=True, ticks=True)
        .configure_axisY(grid=True, domain=False, ticks=False, labelPadding=8,
                         labelBaseline="middle", labelFlush=False, labelBound=False)
        .configure_legend(labelFont=t.FONT_BODY, labelFontSize=11, labelColor=t.INK_SOFT,
                          titleFont=t.FONT_BODY, titleFontSize=11, titleColor=t.INK_SOFT)
        .configure_text(font=t.FONT_BODY, fontSize=12, color=t.INK_SOFT)
    )


def _series_color(text: bool = False):
    """Series colours; for small text the strategy uses the darker accent."""
    colors = dict(t.SERIES_COLORS)
    if text:
        colors[t.STRATEGY] = t.ACCENT_TEXT
    return alt.Color("Series:N", legend=None,
                     scale=alt.Scale(domain=t.CHART_SERIES,
                                     range=[colors[s] for s in t.CHART_SERIES]))


def _year_axis(first: pd.Timestamp, last: pd.Timestamp) -> alt.Axis:
    years = (last - first).days / 365.25
    step = 1 if years <= 7 else 2 if years <= 24 else 5
    return alt.Axis(format="%Y", tickCount={"interval": "year", "step": step},
                    labelOverlap=True, labelFlush=False)


def _month(ts) -> str:
    return pd.Timestamp(ts).strftime("%b %Y")


def _pct(x: float, digits: int = 1) -> str:
    """-0.508 -> '−50.8 %' (true minus, narrow no-break space), as in the rest of the app."""
    if pd.isna(x):
        return "–"
    txt = f"{abs(x) * 100:.{digits}f}{_NNBSP}%"
    return (_MINUS + txt) if round(x * 100, digits) < 0 else txt


def _spread(pixels: list[float], lo: float, hi: float, step: float = _LABEL_STEP) -> list[float]:
    """Move label positions (px from the top) apart so neighbours are >= `step` apart
    and all stay inside [lo, hi] where that is possible."""
    out = list(pixels)
    order = sorted(range(len(out)), key=lambda i: out[i])
    prev = -math.inf
    for i in order:                       # push down
        out[i] = max(out[i], prev + step, lo)
        prev = out[i]
    nxt = math.inf
    for i in reversed(order):             # push back up if we ran over the bottom
        out[i] = min(out[i], nxt - step, hi)
        nxt = out[i]
    return out


def _tidy(wide: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(wide, long) frames with a Date column, restricted to the chart series."""
    wide = wide[t.CHART_SERIES].astype(float).rename_axis("Date").reset_index()
    wide["Date"] = pd.to_datetime(wide["Date"])
    long = wide.melt("Date", var_name="Series", value_name="Value").dropna()
    return wide, long


def _long_name(series: str) -> str:
    return _NAMES.get(series, (series, series))[0]


def _short_name(series: str) -> str:
    return _NAMES.get(series, (series, series))[1]


def _label_column(labels: pd.DataFrame) -> tuple[list, float]:
    """Wide charts: direct labels to the right of the last data point.

    `labels`: Date (x anchor), Series, LabelY (data units), ValueText.
    Layout: the values right-aligned in a fixed monospace column, then the series name.
    Only the strategy is set in semibold. Returns (layers, right padding in px).
    """
    labels = labels.copy()
    labels["Long"] = labels["Series"].map(_long_name)
    value_w = labels["ValueText"].str.len().max() * _MONO_CHAR
    name_dx = _LABEL_GAP + value_w + 7
    visible = _when_wide(1, 0)      # hidden on narrow charts and moved inside the plot there,
    hero = labels["Series"] == t.STRATEGY   # so that they do not take up width
    layers = []
    for part, weight in ((labels[hero], 600), (labels[~hero], 400)):
        if part.empty:
            continue
        base = alt.Chart(part).encode(x="Date:T", y="LabelY:Q", color=_series_color(text=True))
        layers.append(base.mark_text(
            align="right", baseline="middle", dx=_when_wide(_LABEL_GAP + value_w, -40),
            font=t.FONT_MONO,
            fontSize=12, fontWeight=weight, opacity=visible).encode(text="ValueText:N"))
        layers.append(base.mark_text(
            align="left", baseline="middle", dx=_when_wide(name_dx, -200), fontSize=12,
            fontWeight=weight,
            opacity=visible).encode(text="Long:N"))
    # never less than the standard padding, so the time axes of the line charts line up
    pad = max(name_dx + labels["Long"].str.len().max() * _BODY_CHAR + 8, _PAD_WIDE)
    return layers, pad


def _narrow_key(items: pd.DataFrame, with_values: bool = True) -> list:
    """Narrow charts: a one-line colour key above the plot (swatch, short name and,
    if it fits, the value). `items`: Series, ValueText. Laid out from the left edge of
    the chart (over the y-axis labels) with estimated text widths."""
    layers = []
    visible = _when_wide(0, 1)
    left = -_Y_AXIS_WIDTH + 2.0
    for row in items.itertuples(index=False):
        hero = row.Series == t.STRATEGY
        text = _short_name(row.Series) + (f" {row.ValueText}" if with_values else "")
        data = pd.DataFrame({"Text": [text]})
        layers.append(alt.Chart(data).mark_square(
            size=64, opacity=visible, color=t.SERIES_COLORS.get(row.Series, t.INK_SOFT),
            x=left + 5, y=9))
        layers.append(alt.Chart(data).mark_text(
            align="left", baseline="middle", fontSize=11.5, opacity=visible,
            fontWeight=600 if hero else 400, color=t.ACCENT_TEXT if hero else t.INK_SOFT,
            x=left + 14, y=10).encode(text="Text:N"))
        left += 14 + len(text) * (6.9 if hero else 6.3) + 14
    return layers


def _time_x(first, last, pad_wide: float) -> alt.X:
    """Time axis that leaves room on the right for the label column on wide charts."""
    right = _expr(f"width - ({_WIDE} ? {pad_wide:.0f} : {_PAD_NARROW})")
    return alt.X("Date:T", title=None, axis=_year_axis(first, last),
                 scale=alt.Scale(nice=False, range=[0, right]))


def _y_range() -> list:
    """Pixel range of the y scale: narrow charts keep a strip free at the top for the key."""
    return [_expr("height"), _when_wide(0, _KEY_ROOM)]


def _hover_layers(tips: pd.DataFrame, long: pd.DataFrame, y) -> list:
    """Vertical rule that snaps to the nearest month, one tooltip for all series, and a
    dot on each line. `tips`: Date, Month and one preformatted text column per series."""
    hover = alt.selection_point(fields=["Date"], nearest=True, on="pointerover",
                                clear="pointerout", empty=False)
    rule = alt.Chart(tips).mark_rule(color=t.INK_SOFT, strokeWidth=1,
                                     y=_when_wide(0, _KEY_ROOM), y2=_expr("height")).encode(
        x="Date:T", opacity=alt.condition(hover, alt.value(0.55), alt.value(0)),
        tooltip=[alt.Tooltip("Month:N")] +
                [alt.Tooltip(f"{_long_name(s)}:N") for s in t.CHART_SERIES],
    ).add_params(hover)
    dots = alt.Chart(long).mark_point(filled=True, size=46, stroke=t.PAPER, strokeWidth=1.5
                                      ).encode(
        x="Date:T", y=y, color=_series_color(),
        opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    return [rule, dots]


def _tips(wide: pd.DataFrame, fmt) -> pd.DataFrame:
    tips = wide[["Date"]].copy()
    tips["Month"] = wide["Date"].map(_month)
    for s in t.CHART_SERIES:
        tips[_long_name(s)] = wide[s].map(fmt)
    return tips


def _series_lines(long: pd.DataFrame, x, y) -> list:
    """Benchmarks first and thin, the strategy last (on top) and thicker."""
    order = [s for s in t.CHART_SERIES if s != t.STRATEGY] + [t.STRATEGY]
    return [
        alt.Chart(long[long["Series"] == s]).mark_line(
            strokeWidth=_when_wide(2.5, 2) if s == t.STRATEGY else _when_wide(1.5, 1.2),
            strokeJoin="round", strokeCap="round", color=t.SERIES_COLORS[s]).encode(x=x, y=y)
        for s in order
    ]


def _episodes(first: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    """The market episodes that overlap [first, last], clipped to that range."""
    rows = []
    for label, start, end in _EPISODES:
        start, end = max(pd.Timestamp(start), first), min(pd.Timestamp(end), last)
        if start < end:
            rows.append({"Label": label, "Start": start, "End": end})
    return pd.DataFrame(rows, columns=["Label", "Start", "End"])


def _episode_layers(first: pd.Timestamp, last: pd.Timestamp) -> list:
    """Quiet shaded bands with a small label at the top (labels on wide charts only)."""
    bands = _episodes(first, last)
    if bands.empty:
        return []
    layers = [alt.Chart(bands).mark_rect(color=t.INK, opacity=0.045,
                                         y=_when_wide(0, _KEY_ROOM), y2=_expr("height")
                                         ).encode(x="Start:T", x2="End:T")]
    # Label layout for the narrowest "wide" plot (about 440 px); wider only adds room.
    span = max((last - first).days, 1)
    placed: list[tuple[float, float, int]] = []          # (left, right, row)
    rows = []
    for band in bands.itertuples(index=False):
        width = (len(band.Label) * 5.8 + 12) / 440        # as a fraction of the axis
        f0, f1 = (band.Start - first).days / span, (band.End - first).days / span
        flip = f0 + width > 1.0              # no room to the right: right-align at band end
        left, right = (f1 - width, f1) if flip else (f0, f0 + width)
        row = next((r for r in range(3) if all(
            right < a or left > b for a, b, rr in placed if rr == r)), 2)
        placed.append((left, right, row))
        rows.append({"Label": band.Label, "X": band.End if flip else band.Start,
                     "Flip": flip, "Row": row})
    for (flip, row), part in pd.DataFrame(rows).groupby(["Flip", "Row"]):
        layers.append(alt.Chart(part).mark_text(
            align="right" if flip else "left", baseline="middle", dx=-4 if flip else 4,
            fontSize=10.5, color=t.INK_SOFT, opacity=_when_wide(1, 0),
        ).encode(x="X:T", y=alt.value(9 + 13 * int(row)), text="Label:N"))
    return layers


def _thin(ticks: list[float], to_px, min_gap: float = 22) -> list[float]:
    """Drop ticks that would sit closer than `min_gap` px to the previous one (1 is kept)."""
    out: list[float] = []
    for v in sorted(ticks, key=lambda v: (v != 1, abs(math.log(v)))):   # 1 first, then outward
        if all(abs(to_px(v) - to_px(o)) >= min_gap for o in out):
            out.append(v)
    return sorted(out)


# --------------------------------------------------------------------------
# 1. Cumulative performance
# --------------------------------------------------------------------------
def cumulative_chart(wealth: pd.DataFrame, log: bool) -> alt.TopLevelMixin:
    """Growth of 1. `wealth`: month-end index, columns = tokens.CHART_SERIES, first row = 1."""
    wide, long = _tidy(wealth)
    first, last = long["Date"].min(), long["Date"].max()
    vmin, vmax = long["Value"].min(), long["Value"].max()
    height = H_CUMULATIVE

    if log:
        lo, hi = vmin * 0.95, vmax * 1.05

        def to_px(v): return height * (math.log(hi) - math.log(v)) / (math.log(hi) - math.log(lo))
        def to_value(p): return math.exp(math.log(hi) - p / height * (math.log(hi) - math.log(lo)))

        ticks = [v for v in LOG_TICKS if lo <= v <= hi]
        if len(ticks) < 4:                 # short samples: a narrow range needs finer ticks
            ticks = [v for v in LOG_TICKS_FINE if lo <= v <= hi]
        scale = alt.Scale(type="log", domain=[lo, hi], nice=False, range=_y_range())
        axis = alt.Axis(format="~g", values=_thin(ticks, to_px), **_Y_EXTENT)
    else:
        margin = max(vmax - vmin, 1e-9) * 0.05
        lo, hi = vmin - margin, vmax + margin
        scale = alt.Scale(domain=[lo, hi], nice=False, zero=False, range=_y_range())
        axis = alt.Axis(format="~g", tickCount=6, **_Y_EXTENT)

        def to_px(v): return height * (hi - v) / (hi - lo)
        def to_value(p): return hi - p / height * (hi - lo)

    # Final value of each series: label column on wide charts (moved apart where the
    # labels would collide), key above the plot on narrow charts.
    ends = long[long["Date"] == last].reset_index(drop=True)
    ends["ValueText"] = ends["Value"].map("{:.2f}".format)
    ends["LabelY"] = [to_value(p) for p in
                      _spread([to_px(v) for v in ends["Value"]], 8, height - 8)]
    label_layers, pad_wide = _label_column(ends)

    x = _time_x(first, last, pad_wide)
    y = alt.Y("Value:Q", title=None, scale=scale, axis=axis)
    tips = _tips(wide, lambda v: "–" if pd.isna(v) else f"{v:.2f}")

    layers = _episode_layers(first, last)
    if lo <= 1 <= hi:
        layers.append(alt.Chart(pd.DataFrame({"Date": [first], "End": [last], "Value": [1.0]})
                                ).mark_rule(color=t.INK_FAINT, strokeWidth=1, opacity=0.8
                                            ).encode(x=x, x2="End:T", y=y))
    layers += _series_lines(long, x, y)
    layers.append(alt.Chart(ends).mark_point(filled=True, size=52, opacity=1, stroke=t.PAPER,
                                             strokeWidth=1.5).encode(
        x="Date:T", y="Value:Q", color=_series_color()))
    layers += label_layers
    layers += _narrow_key(ends)
    layers += _hover_layers(tips, long, y)
    return _style(alt.layer(*layers).properties(height=height))


# --------------------------------------------------------------------------
# 2. Drawdowns
# --------------------------------------------------------------------------
def drawdown_chart(dd: pd.DataFrame) -> alt.TopLevelMixin:
    """Drawdowns. `dd`: month-end index, columns = tokens.CHART_SERIES, values <= 0."""
    wide, long = _tidy(dd)
    first, last = long["Date"].min(), long["Date"].max()
    height = H_DRAWDOWN
    lo = min(long["Value"].min() * 1.08, -0.01)

    def to_px(v): return height * v / lo
    def to_value(p): return p / height * lo

    # Worst point of each series: a dot at the trough, a dotted "low-water mark" from
    # there to the right edge and the value as a direct label (key on narrow charts).
    worst = long.loc[long.groupby("Series")["Value"].idxmin()]
    worst = worst.set_index("Series").loc[t.CHART_SERIES].reset_index()
    worst["End"] = last
    worst["ValueText"] = worst["Value"].map(_pct)
    labels = worst.assign(Date=last)
    label_px = _spread([to_px(v) for v in worst["Value"]], 22, height - 8)
    labels["LabelY"] = [to_value(p) for p in label_px]
    label_layers, pad_wide = _label_column(labels)

    x = _time_x(first, last, pad_wide)
    y = alt.Y("Value:Q", title=None,
              scale=alt.Scale(domain=[lo, 0], nice=False, range=_y_range()),
              axis=alt.Axis(labelExpr=_PCT_AXIS, tickCount=6, **_Y_EXTENT))

    # narrow charts: the value sits on its low-water line at the right edge (paper halo
    # behind the text so that lines crossing it do not hurt legibility)
    narrow_values = []
    hero = labels["Series"] == t.STRATEGY
    for part, weight in ((labels[hero], 600), (labels[~hero], 400)):
        for halo in (True, False):
            narrow_values.append(alt.Chart(part).mark_text(
                align="right", baseline="bottom", dy=-3, dx=-2, font=t.FONT_MONO,
                fontSize=11.5, fontWeight=weight, opacity=_when_wide(0, 1),
                **({"stroke": t.PAPER, "strokeWidth": 4, "strokeJoin": "round"} if halo else {}),
            ).encode(x="Date:T", y="LabelY:Q", text="ValueText:N",
                     color=_series_color(text=True)))

    strategy_rows = long[long["Series"] == t.STRATEGY]
    header = pd.DataFrame({"Date": [last], "LabelY": [to_value(min(label_px) - 16)],
                           "Text": ["Worst loss"]})
    layers = [
        alt.Chart(strategy_rows).mark_area(color=t.ACCENT, opacity=0.25).encode(
            x=x, y=y, y2=alt.datum(0)),
        *_series_lines(long, x, y),
        alt.Chart(worst).mark_rule(strokeWidth=1, strokeDash=[2, 3], opacity=0.9).encode(
            x="Date:T", x2="End:T", y="Value:Q", color=_series_color()),
        alt.Chart(worst).mark_point(filled=True, size=52, opacity=1, stroke=t.PAPER,
                                    strokeWidth=1.5).encode(
            x="Date:T", y="Value:Q", color=_series_color()),
        alt.Chart(header).mark_text(align="left", baseline="middle",
                                    dx=_when_wide(_LABEL_GAP, -200), fontSize=10.5, color=t.INK_SOFT, opacity=_when_wide(1, 0)
                                    ).encode(x="Date:T", y="LabelY:Q", text="Text:N"),
        *label_layers,
        *_narrow_key(worst, with_values=False),
        *narrow_values,
        *_hover_layers(_tips(wide, _pct), long, y),
    ]
    return _style(alt.layer(*layers).properties(height=height))


# --------------------------------------------------------------------------
# 3. Allocation: "barcode" of the assets held and, directly below it, the cash share.
#    Both use the same x scale (left gutter, right edge, month boundaries).
# --------------------------------------------------------------------------
def _month_bounds(index: pd.Index) -> tuple[pd.Series, pd.Series]:
    """First day of each month and first day of the following month (cells then tile)."""
    start = pd.Series(pd.DatetimeIndex(index).to_period("M").to_timestamp(), index=index)
    return start, start + pd.offsets.MonthBegin(1)


def _gutter_x(axis) -> alt.X:
    return alt.X("Start:T", title=None, axis=axis,
                 scale=alt.Scale(nice=False, range=[_expr(_GUTTER), _expr("width")]))


def _caption(text: str, y_px: float):
    """Small heading at the top left of the plotting area."""
    return alt.Chart(pd.DataFrame({"Text": [text]})).mark_text(
        align="left", baseline="middle", fontSize=11.5, fontWeight=600, color=t.INK,
        x=_expr(_GUTTER), y=y_px).encode(text="Text:N")


def allocation_chart(weights: pd.DataFrame, names: dict[str, str]) -> alt.TopLevelMixin:
    """Which asset was held when. `weights`: month-end index, one column per ticker,
    values 0.0 or 0.2. `names`: ticker -> asset-class label."""
    weights = weights.astype(float).fillna(0.0)
    tickers = list(weights.columns)
    start, end = _month_bounds(weights.index)
    first, last = start.iloc[0], end.iloc[-1]

    # Row i occupies [i, i + 1] on a reversed axis, its strip the middle part of it.
    # The caption and the key sit above the first row.
    top, strip0, strip1 = -0.8, 0.16, 0.84
    runs, cells, rows = [], [], []
    for i, tk in enumerate(tickers):
        held = weights[tk] > 0
        rows.append({"Ticker": tk, "Name": names.get(tk, ""), "Y": i + 0.5,
                     "Y0": i + strip0, "Y1": i + strip1, "Start": first, "End": last})
        block = (held != held.shift()).cumsum()
        for _, part in held[held].groupby(block[held]):       # merge months into runs
            runs.append({"Start": start[part.index[0]], "End": end[part.index[-1]],
                         "Y0": i + strip0, "Y1": i + strip1})
        for d in weights.index:
            w = weights.at[d, tk]
            cells.append({"Start": start[d], "End": end[d], "Y0": i, "Y1": i + 1,   # whole row
                          "Asset": f"{tk} · {names.get(tk, '')}".rstrip(" ·"),
                          "Month": _month(d),
                          "Position": f"Held {w * 100:.0f}{_NNBSP}%" if w > 0 else "In cash"})
    rows, cells = pd.DataFrame(rows), pd.DataFrame(cells)
    runs = pd.DataFrame(runs, columns=["Start", "End", "Y0", "Y1"])

    x = _gutter_x(axis=None)       # the cash chart directly below carries the year labels
    y = alt.Y("Y0:Q", axis=None, scale=alt.Scale(domain=[top, len(tickers)], reverse=True,
                                                 nice=False, zero=False))
    layers = [
        alt.Chart(rows).mark_rect(color=t.GRID).encode(x=x, x2="End:T", y=y, y2="Y1:Q"),
        alt.Chart(runs).mark_rect(color=t.ACCENT).encode(x="Start:T", x2="End:T",
                                                         y="Y0:Q", y2="Y1:Q"),
        # left gutter: ticker always, asset-class name on wide charts only
        alt.Chart(rows).mark_text(align="left", baseline="middle", font=t.FONT_MONO,
                                  fontSize=11.5, fontWeight=600, color=t.INK).encode(
            x=alt.value(0), y="Y:Q", text="Ticker:N"),
        alt.Chart(rows).mark_text(align="left", baseline="middle", fontSize=11.5,
                                  color=t.INK_SOFT, limit=_GUTTER_WIDE - 44,
                                  opacity=_when_wide(1, 0)).encode(
            x=alt.value(34), y="Y:Q", text="Name:N"),
        _caption("Assets held", 9),
    ]
    # Key (text, not colour alone), right-aligned above the first row
    for label, colour, text_x, box_x in (
            ("In cash", t.GRID, "width", "width - 46"),
            (f"Held (20{_NNBSP}% each)", t.ACCENT, "width - 66", "width - 160")):
        layers.append(alt.Chart(pd.DataFrame({"Text": [label]})).mark_text(
            align="right", baseline="middle", fontSize=11, color=t.INK_SOFT,
            x=_expr(text_x), y=9).encode(text="Text:N"))
        layers.append(alt.Chart(pd.DataFrame({"Text": [label]})).mark_square(
            size=90, color=colour, opacity=1, stroke=t.RULE, strokeWidth=1,
            x=_expr(box_x), y=9))
    layers.append(alt.Chart(cells).mark_rect(color=t.INK, opacity=0).encode(
        x="Start:T", x2="End:T", y="Y0:Q", y2="Y1:Q",
        tooltip=[alt.Tooltip("Asset:N"), alt.Tooltip("Month:N"), alt.Tooltip("Position:N")]))
    return _style(alt.layer(*layers).properties(height=H_ALLOCATION))


def cash_chart(cash: pd.Series) -> alt.TopLevelMixin:
    """Share of the strategy held in cash each month (0-1)."""
    cash = cash.astype(float).fillna(0.0)
    start, end = _month_bounds(cash.index)
    first, last = start.iloc[0], end.iloc[-1]
    months = pd.DataFrame({"Start": start.values, "End": end.values, "Cash": cash.values})
    months["Month"] = [_month(d) for d in cash.index]
    months["Cash share"] = months["Cash"].map(lambda v: _pct(v, 0))
    # one continuous step path (no seams); repeat the last value at the end of the last month
    steps = pd.concat([months[["Start", "Cash"]],
                       pd.DataFrame({"Start": [last], "Cash": [months["Cash"].iloc[-1]]})],
                      ignore_index=True)
    # y axis drawn by hand inside the left gutter so the plot aligns with the chart above
    ticks = pd.DataFrame({"Cash": [0, 0.2, 0.4, 0.6, 0.8, 1.0]})
    ticks["Text"] = ticks["Cash"].map(lambda v: _pct(v, 0))

    x = _gutter_x(axis=_year_axis(first, last))
    y = alt.Y("Cash:Q", axis=None,
              scale=alt.Scale(domain=[0, 1], nice=False,
                              range=[_expr("height"), _CAPTION_ROOM]))
    layers = [
        alt.Chart(ticks).mark_rule(color=t.GRID, strokeWidth=1, x=_expr(_GUTTER),
                                   x2=_expr("width")).encode(y=y),
        alt.Chart(ticks).mark_text(align="right", baseline="middle", font=t.FONT_MONO,
                                   fontSize=11, color=t.INK_SOFT,
                                   x=_expr(f"{_GUTTER} - 8")).encode(y=y, text="Text:N"),
    ]
    bands = _episodes(first, last)
    if not bands.empty:
        layers.append(alt.Chart(bands).mark_rect(color=t.INK, opacity=0.05, y=_CAPTION_ROOM,
                                                 y2=_expr("height")).encode(x=x, x2="End:T"))
    layers += [
        alt.Chart(steps).mark_area(interpolate="step-after", color=t.INK_SOFT,
                                   opacity=0.38).encode(x=x, y=y, y2=alt.datum(0)),
        _caption("Share of the portfolio in cash", 6),
        alt.Chart(months).mark_rect(color=t.INK, opacity=0, y=_CAPTION_ROOM,
                                    y2=_expr("height")).encode(
            x="Start:T", x2="End:T",
            tooltip=[alt.Tooltip("Month:N"), alt.Tooltip("Cash share:N")]),
    ]
    return _style(alt.layer(*layers).properties(height=H_CASH))
