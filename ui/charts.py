"""Altair charts. Each function takes finished series from strategy.py and returns a chart.

The charts mirror the figures of the notebook (same series, same colours) and add what a
screen can do and paper cannot: move the pointer over a chart to read every value of that
month. Nothing in here calculates a financial number.

Dates: as in the notebook, a month is labelled by its first day and the value belongs to
the END of that month.
"""

from __future__ import annotations

import altair as alt
import pandas as pd

from ui import tokens as t

H_CUMULATIVE, H_DRAWDOWN, H_ALLOCATION, H_CALENDAR = 370, 330, 250, 270

# how each line is drawn: (dash pattern, width)
_LINE_STYLE = {
    t.STRATEGY: ([1, 0], 3.0),
    t.GROSS: ([2, 3], 1.5),
    t.EQUAL_WEIGHT: ([1, 0], 1.8),
    t.SPY: ([1, 0], 1.8),
    t.BASELINE: ([6, 4], 2.0),
}
# Axis numbers in percent without the sign: the unit is in the axis title, as in the notebook
_PCT_AXIS = "replace(format(datum.value * 100, '.0f'), '-', '\u2212')"

# Axis titles of the notebook's figures (ax.set_ylabel(...)); the x axes have no title there
Y_CUMULATIVE = "value of USD 1"
Y_DRAWDOWN = "drawdown (%)"
Y_ALLOCATION = "% of portfolio"
Y_CALENDAR = "return (%)"


def _style(chart, legend: bool = True):
    """Shared look: no frame, quiet horizontal grid, the app's font."""
    return (
        chart.configure(background="transparent", font="Inter",
                        padding={"left": 0, "right": 4, "top": 4, "bottom": 0})
        .configure_view(stroke=None)
        .configure_axis(labelColor=t.SLATE, labelFontSize=11.5, labelFont="Inter",
                        titleColor=t.INK, titleFont="Inter", titleFontSize=12, titleFontWeight=500,
                        titlePadding=10,
                        domain=False, ticks=False, gridColor=t.RULE, gridOpacity=1, labelPadding=8)
        .configure_axisX(grid=False, labelFlush=True)
        .configure_legend(orient="top", direction="horizontal", title=None, labelColor=t.INK,
                          labelFontSize=12.5, labelFont="Inter", symbolStrokeWidth=3, symbolSize=260,
                          columnPadding=18, padding=0, offset=10, labelLimit=320,
                          disable=not legend)
    )


def _long(wide: pd.DataFrame) -> pd.DataFrame:
    return (wide.rename_axis("Date").reset_index()
            .melt("Date", var_name="Series", value_name="Value").dropna(subset=["Value"]))


def _pct_text(x: float, signed: bool = False, digits: int = 1) -> str:
    """Percent as on the rest of the page: true minus sign, narrow space before "%"."""
    if pd.isna(x):
        return "–"
    if abs(x) < 0.5 * 10 ** -(digits + 2):          # no "-0.0 %"
        x = 0.0
    return f"{x * 100:{'+' if signed else ''}.{digits}f} %".replace("-", "−")


def _num_text(x: float) -> str:
    return "–" if pd.isna(x) else f"{x:.2f}".replace("-", "−")


def _safe(wide: pd.DataFrame, fmt) -> tuple[pd.DataFrame, list[tuple[str, str]]]:
    """Wide table with field names that Vega can address (s0, s1, ...) for the tooltips;
    the values are already formatted as text with `fmt`."""
    keys = [(f"s{i}", str(col)) for i, col in enumerate(wide.columns)]
    safe = wide.apply(lambda col: col.map(fmt))
    safe.columns = [k for k, _ in keys]
    return safe.rename_axis("Date").reset_index(), keys


def _hover(wide: pd.DataFrame, fmt):
    """Pointer selection + a vertical rule that carries one tooltip with every series.
    `fmt` turns a value into the text shown in the tooltip."""
    safe, keys = _safe(wide, fmt)
    nearest = alt.selection_point(name="hover", nearest=True, on="pointerover", fields=["Date"],
                                  empty=False, clear="pointerout")
    tips = [alt.Tooltip("Date:T", title="Month", format="%b %Y")] + [
        alt.Tooltip(f"{k}:N", title=name) for k, name in keys]
    rule = (alt.Chart(safe).mark_rule(color=t.INK_FAINT, strokeWidth=1)
            .encode(x=alt.X("Date:T", title=None),
                    opacity=alt.condition(nearest, alt.value(1), alt.value(0)), tooltip=tips)
            .add_params(nearest))
    return nearest, rule


def _color(series: list[str], legend: bool = True):
    return alt.Color("Series:N", sort=series,
                     scale=alt.Scale(domain=series, range=[t.SERIES_COLORS[s] for s in series]),
                     legend=alt.Legend(symbolType="stroke") if legend else None)


def _x_time():
    return alt.X("Date:T", title=None, axis=alt.Axis(format="%Y", tickCount="year", labelOverlap=True))


# ------------------------------------------------------------------------------
# 1. Cumulative performance (Figure 1 of the notebook)
# ------------------------------------------------------------------------------
def cumulative_chart(growth: pd.DataFrame, log: bool) -> alt.TopLevelMixin:
    """Value of 1 for every column of `growth` (strategy, benchmarks, optional baseline)."""
    series = [s for s in _LINE_STYLE if s in growth.columns]
    growth = growth[series]
    long = _long(growth)
    lo, hi = float(long["Value"].min()), float(long["Value"].max())
    scale = (alt.Scale(type="log", domain=[lo * 0.94, hi * 1.06], nice=False) if log
             else alt.Scale(domain=[min(lo * 0.9, 0.9), hi * 1.05], nice=False, zero=False))
    y = alt.Y("Value:Q", title=Y_CUMULATIVE, scale=scale, axis=alt.Axis(format=".1f", tickCount=6))

    nearest, rule = _hover(growth, _num_text)
    one = (alt.Chart(pd.DataFrame({"y": [1.0]})).mark_rule(color=t.INK, strokeWidth=0.8)
           .encode(y=alt.Y("y:Q", title=Y_CUMULATIVE)))
    legend = alt.Legend(symbolType="stroke", columns=3 if len(series) > 4 else 0)
    color = alt.Color("Series:N", sort=series, legend=legend,
                      scale=alt.Scale(domain=series, range=[t.SERIES_COLORS[s] for s in series]))
    lines = (alt.Chart(long).mark_line(strokeCap="round", strokeJoin="round")
             .encode(x=_x_time(), y=y, color=color,
                     strokeDash=alt.StrokeDash("Series:N", legend=None, scale=alt.Scale(
                         domain=series, range=[_LINE_STYLE[s][0] for s in series])),
                     strokeWidth=alt.StrokeWidth("Series:N", legend=None, scale=alt.Scale(
                         domain=series, range=[_LINE_STYLE[s][1] for s in series])),
                     order=alt.Order("Date:T")))
    dots = (alt.Chart(long).mark_circle(size=70, stroke="#FFFFFF", strokeWidth=1.5)
            .encode(x=alt.X("Date:T", title=None), y=y, color=_color(series, legend=False),
                    opacity=alt.condition(nearest, alt.value(1), alt.value(0))))
    return _style(alt.layer(one, lines, rule, dots).properties(height=H_CUMULATIVE))


# ------------------------------------------------------------------------------
# 2. Drawdowns (Figure 2 of the notebook)
# ------------------------------------------------------------------------------
def drawdown_chart(dd: pd.DataFrame) -> alt.TopLevelMixin:
    """`dd`: drawdowns as NEGATIVE numbers (0 = at the high-water mark), one column per
    portfolio. Areas for the equal-weight benchmark and the strategy, a line for SPY."""
    series = [s for s in [t.EQUAL_WEIGHT, t.SPY, t.STRATEGY, t.BASELINE] if s in dd.columns]
    dd = dd[series]
    long = _long(dd)
    y = alt.Y("Value:Q", title=Y_DRAWDOWN, axis=alt.Axis(labelExpr=_PCT_AXIS, tickCount=5),
              scale=alt.Scale(domain=[float(long["Value"].min()) * 1.06, 0], nice=False))
    nearest, rule = _hover(dd, _pct_text)
    base = alt.Chart(long).encode(x=_x_time(), y=y)

    layers = []
    if t.EQUAL_WEIGHT in series:
        layers.append(base.transform_filter(alt.datum.Series == t.EQUAL_WEIGHT)
                      .mark_area(color=t.GREY, opacity=0.55, interpolate="step-after"))
    layers.append(base.transform_filter(alt.datum.Series == t.STRATEGY)
                  .mark_area(color=t.COBALT, opacity=0.9, interpolate="step-after"))
    line_series = [s for s in [t.SPY, t.BASELINE] if s in series]
    layers.append(base.transform_filter(alt.FieldOneOfPredicate(field="Series", oneOf=line_series))
                  .mark_line(interpolate="step-after", strokeWidth=1.6)
                  .encode(color=_color(series),
                          strokeDash=alt.StrokeDash("Series:N", legend=None, scale=alt.Scale(
                              domain=series, range=[_LINE_STYLE[s][0] for s in series]))))
    return _style(alt.layer(*layers, rule).properties(height=H_DRAWDOWN))


# ------------------------------------------------------------------------------
# 3. Allocation over time (Figure 3 of the notebook)
# ------------------------------------------------------------------------------
def allocation_chart(w: pd.DataFrame, w_cash: pd.Series, names: dict[str, str]) -> alt.TopLevelMixin:
    """Share of the portfolio in each ETF and in cash, month by month (stacked to 100 %)."""
    alloc = pd.concat([w, w_cash.rename("Cash")], axis=1).astype(float)
    order = list(alloc.columns)
    labels = {c: f"{c} ({names.get(c, 'T-bills')})" for c in order}       # as in the notebook's legend
    # one extra row, so that the step of the last month is as wide as the others
    closing = alloc.iloc[[-1]].copy()
    closing.index = closing.index + pd.offsets.MonthBegin(1)
    alloc = pd.concat([alloc, closing])
    # where each band starts and ends on the 0-100 % axis (layout only: the bands are piled up)
    top = alloc.cumsum(axis=1)
    bottom = top - alloc
    long = pd.concat([
        pd.DataFrame({"Date": alloc.index, "Asset": c, "Weight": alloc[c].values,
                      "Bottom": bottom[c].values, "Top": top[c].values}) for c in order])
    long["Label"] = long["Asset"].map(labels)
    long["Weight text"] = long["Weight"].map(lambda x: _pct_text(x, digits=0))
    domain = [labels[c] for c in order]

    chart = (alt.Chart(long).mark_area(interpolate="step-after", strokeWidth=0, opacity=1)
             .encode(x=_x_time(),
                     y=alt.Y("Top:Q", title=Y_ALLOCATION, stack=None, scale=alt.Scale(domain=[0, 1], nice=False),
                             axis=alt.Axis(labelExpr=_PCT_AXIS, tickCount=5)),
                     y2="Bottom:Q",
                     color=alt.Color("Label:N", sort=domain,
                                     legend=alt.Legend(symbolType="square", symbolSize=140, columns=3),
                                     scale=alt.Scale(domain=domain, range=[t.ASSET_COLORS[c] for c in order])),
                     tooltip=[alt.Tooltip("Date:T", title="Month", format="%b %Y"),
                              alt.Tooltip("Label:N", title="Position"),
                              alt.Tooltip("Weight text:N", title="Weight")]))
    return _style(chart.properties(height=H_ALLOCATION))


# ------------------------------------------------------------------------------
# 4. Calendar-year returns (Figure 4 of the notebook)
# ------------------------------------------------------------------------------
def calendar_chart(calendar: pd.DataFrame) -> alt.TopLevelMixin:
    """Return of each calendar year, one bar per portfolio."""
    series = [s for s in [t.STRATEGY, t.EQUAL_WEIGHT, t.SPY] if s in calendar.columns]
    long = (calendar[series].rename_axis("Year").reset_index()
            .melt("Year", var_name="Series", value_name="Value"))
    long["Return text"] = long["Value"].map(lambda x: _pct_text(x, signed=True))
    zero = (alt.Chart(pd.DataFrame({"y": [0.0]})).mark_rule(color=t.INK, strokeWidth=0.8)
            .encode(y=alt.Y("y:Q", title=Y_CALENDAR)))
    bars = (alt.Chart(long).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2)
            .encode(x=alt.X("Year:O", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True)),
                    xOffset=alt.XOffset("Series:N", sort=series),
                    y=alt.Y("Value:Q", title=Y_CALENDAR, axis=alt.Axis(labelExpr=_PCT_AXIS, tickCount=6)),
                    color=alt.Color("Series:N", sort=series, legend=alt.Legend(symbolType="square", symbolSize=140),
                                    scale=alt.Scale(domain=series, range=[t.SERIES_COLORS[s] for s in series])),
                    tooltip=[alt.Tooltip("Year:O"), alt.Tooltip("Series:N", title="Portfolio"),
                             alt.Tooltip("Return text:N", title="Return")]))
    return _style(alt.layer(bars, zero).properties(height=H_CALENDAR))
