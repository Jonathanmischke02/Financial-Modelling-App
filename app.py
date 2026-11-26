"""
Streamlit app - Trend-Following Tactical Asset Allocation
(2270 Financial Modeling, Nova SBE - group assignment, optional app).

This file contains the user interface only. Every number shown is calculated
in strategy.py, the same module the group's notebook uses.
"""

from __future__ import annotations

import time

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import strategy

st.set_page_config(page_title="Trend-Following TAA", page_icon="📈", layout="wide")

# --------------------------------------------------------------------------
# Constants (display only)
# --------------------------------------------------------------------------
STRATEGY = "Trend strategy"
GROSS = "Trend strategy (gross)"
EQUAL_WEIGHT = "Equal weight 5 assets"
SPY = "SPY"
CHART_SERIES = [STRATEGY, EQUAL_WEIGHT, SPY]
# fixed colour per series (colour-blind-safe order: blue, orange, aqua)
SERIES_COLORS = ["#257de0", "#f47230", "#00b894"]
CASH_COLOR = "#257de0"
LOG_TICKS = [0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32]

PCT_ROWS = ["Ann. return", "Ann. volatility", "Alpha (ann.)", "Max drawdown"]
RATIO_ROWS = ["Sharpe ratio", "Beta", "Information ratio"]
TABLE_COLUMNS = ["Ann. return", "Ann. volatility", "Sharpe ratio", "Alpha (ann.)",
                 "Beta", "Information ratio", "Max drawdown"]

EVAL_START = pd.Timestamp(strategy.EVAL_START)
EVAL_END = pd.Timestamp(strategy.EVAL_END)
START_OPTIONS = list(pd.date_range(EVAL_START, "2021-12-31", freq="ME"))


# --------------------------------------------------------------------------
# Data (cached for 24 h so that Yahoo / FRED are queried at most once a day)
# --------------------------------------------------------------------------
@st.cache_data(ttl=24 * 3600, show_spinner="Downloading prices (Yahoo Finance) and T-bill rates (FRED) …")
def load_data() -> tuple[pd.DataFrame, pd.Series]:
    last_error: Exception | None = None
    for attempt in range(2):                       # one retry - Yahoo sometimes rate-limits
        try:
            return strategy.load_prices(), strategy.load_rf()
        except Exception as exc:                   # noqa: BLE001 - shown to the user below
            last_error = exc
            if attempt == 0:
                time.sleep(1.5)
    raise last_error


# --------------------------------------------------------------------------
# Formatting helpers
# --------------------------------------------------------------------------
def fmt_pct(x: float) -> str:
    return "–" if pd.isna(x) else f"{x * 100:.2f} %"


def fmt_ratio(x: float) -> str:
    return "–" if pd.isna(x) else f"{x:.2f}"


def format_table(table: pd.DataFrame) -> pd.DataFrame:
    """Format numbers as strings ourselves (a Styler would print NaN as 'None')."""
    out = pd.DataFrame(index=table.index)
    for col in TABLE_COLUMNS:
        out[col] = table[col].map(fmt_pct if col in PCT_ROWS else fmt_ratio)
    out.index.name = "Portfolio"
    return out


def month(ts: pd.Timestamp) -> str:
    return pd.Timestamp(ts).strftime("%b %Y")


# --------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------
def line_chart(wide: pd.DataFrame, y_title: str, y_format: str, log: bool = False,
               height: int = 420) -> alt.LayerChart:
    """Multi-series line chart with a hover rule that shows all series at once."""
    wide = wide[CHART_SERIES].rename_axis("Date").reset_index()
    long = wide.melt("Date", var_name="Portfolio", value_name="Value")

    if log:
        lo, hi = long["Value"].min(), long["Value"].max()
        scale = alt.Scale(type="log", domain=[lo * 0.95, hi * 1.05], nice=False)
        axis = alt.Axis(format=y_format,
                        values=[v for v in LOG_TICKS if lo * 0.95 <= v <= hi * 1.05])
    else:
        scale = alt.Scale(zero=False)
        axis = alt.Axis(format=y_format)

    color = alt.Color("Portfolio:N",
                      scale=alt.Scale(domain=CHART_SERIES, range=SERIES_COLORS),
                      legend=alt.Legend(orient="bottom", title=None))
    lines = alt.Chart(long).mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("Value:Q", title=y_title, scale=scale, axis=axis),
        color=color,
    )

    hover = alt.selection_point(fields=["Date"], nearest=True, on="pointerover",
                                clear="pointerout", empty=False)
    tooltip = [alt.Tooltip("Date:T", format="%b %Y")] + \
              [alt.Tooltip(f"{name}:Q", format=y_format) for name in CHART_SERIES]
    rule = alt.Chart(wide).mark_rule(color="#888888").encode(
        x="Date:T",
        opacity=alt.condition(hover, alt.value(0.7), alt.value(0)),
        tooltip=tooltip,
    ).add_params(hover)

    return alt.layer(lines, rule).properties(height=height)


def cash_chart(cash: pd.DataFrame, height: int = 320) -> alt.Chart:
    data = cash.rename_axis("Date").reset_index().rename(columns={"cash": "Cash share"})
    return alt.Chart(data).mark_area(
        interpolate="step-after", color=CASH_COLOR, opacity=0.55,
        line={"color": CASH_COLOR, "strokeWidth": 1},
    ).encode(
        x=alt.X("Date:T", title=None),
        y=alt.Y("Cash share:Q", title="Share of portfolio in cash",
                scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format=".0%")),
        tooltip=[alt.Tooltip("Date:T", format="%b %Y"),
                 alt.Tooltip("Cash share:Q", format=".0%")],
    ).properties(height=height)


# --------------------------------------------------------------------------
# Sidebar - assumptions the user can change
# --------------------------------------------------------------------------
with st.sidebar:
    st.header("Assumptions")
    sma_window = st.slider(
        "Moving-average window (months)", min_value=3, max_value=12,
        value=strategy.SMA_WINDOW, step=1,
        help="An asset is held only while its month-end price is above the simple "
             "moving average of its last N month-end prices. Faber (2007) uses 10 months.",
    )
    cost_bps = st.slider(
        "Transaction costs (bp per unit of one-way turnover)", min_value=0, max_value=50,
        value=int(strategy.COST_BPS), step=5,
        help="Charged on every trade in the risky assets, for the strategy and for the "
             "equal-weight benchmark. 10 bp = 0.10 % of the amount traded.",
    )
    start = st.select_slider(
        "Start of evaluation", options=START_OPTIONS, value=START_OPTIONS[0],
        format_func=month,
        help=f"The evaluation always ends in {month(EVAL_END)}.",
    )
    benchmark = st.radio(
        "Benchmark for alpha, beta and information ratio", [EQUAL_WEIGHT, SPY],
        help="The equal-weight portfolio holds the same five assets without the trend "
             "filter, so it isolates the effect of the filter.",
    )
    log_scale = st.checkbox("Log scale for cumulative performance", value=True)
    st.divider()
    st.caption("Defaults: 10-month window, 10 bp costs, start Jan 2007, equal-weight "
               "benchmark. These reproduce the numbers in the prospectus.")

# --------------------------------------------------------------------------
# Data and backtest
# --------------------------------------------------------------------------
try:
    px_m, rf = load_data()
    bt = strategy.run_backtest(px_m, rf, sma_window=sma_window, cost_bps=float(cost_bps),
                               start=start, end=EVAL_END)
    table = strategy.stats_table(bt, benchmark)
except Exception as exc:  # noqa: BLE001
    st.title("Trend-Following Tactical Asset Allocation")
    st.error(
        "The market data could not be loaded or processed. Yahoo Finance sometimes "
        "rate-limits cloud servers; please reload the page in a few minutes.\n\n"
        f"Details: {type(exc).__name__}: {exc}"
    )
    st.stop()

returns, detail, eff_start = bt["returns"], bt["detail"], bt["eff_start"]
is_default = (sma_window == strategy.SMA_WINDOW and cost_bps == strategy.COST_BPS
              and start == EVAL_START and benchmark == EQUAL_WEIGHT)
period_txt = f"{month(eff_start)} – {month(returns.index[-1])}"

# --------------------------------------------------------------------------
# 1. Title and description
# --------------------------------------------------------------------------
st.title("Trend-Following Tactical Asset Allocation")
st.markdown(
    "A rules-based portfolio of five asset classes: US equities, developed ex-US equities, "
    "US Treasuries, real estate and commodities, each with a 20 % base weight. At every "
    "month end, an asset stays in the portfolio only if its price is above its moving "
    "average; otherwise its 20 % is parked in cash at the 3-month T-bill rate "
    "(Faber, 2007). It is designed for **pension funds and endowments**: long-horizon "
    "investors for whom deep drawdowns damage funding ratios and payouts, and who need a "
    "transparent, mechanical rule."
)

# --------------------------------------------------------------------------
# 2. Default vs variant
# --------------------------------------------------------------------------
if is_default:
    st.success(f"Default assumptions – these numbers match the prospectus. ({period_txt})")
else:
    st.info(
        "You are viewing a variant of the prospectus strategy: "
        f"{sma_window}-month moving average, {cost_bps} bp transaction costs, "
        f"benchmark {benchmark}, {period_txt}. "
        "The prospectus uses 10 months, 10 bp, the equal-weight benchmark and Jan 2007."
    )
if eff_start > start:
    st.caption(
        f"The evaluation starts in {month(eff_start)} instead of {month(start)}: a "
        f"{sma_window}-month moving average needs {sma_window} month-end prices of every "
        "asset before the first signal exists (DBC starts trading in Feb 2006)."
    )

# --------------------------------------------------------------------------
# 3. Headline metrics (strategy after costs vs chosen benchmark)
# --------------------------------------------------------------------------
strat_row, bench_row = table.loc[STRATEGY], table.loc[benchmark]
bench_short = "equal weight" if benchmark == EQUAL_WEIGHT else "SPY"


def pp_delta(col: str) -> str:
    return f"{(strat_row[col] - bench_row[col]) * 100:+.2f} pp vs {bench_short}"


m1, m2, m3, m4 = st.columns(4)
m1.metric("Ann. return", fmt_pct(strat_row["Ann. return"]), pp_delta("Ann. return"),
          border=True)
m2.metric("Ann. volatility", fmt_pct(strat_row["Ann. volatility"]),
          pp_delta("Ann. volatility"), delta_color="inverse", border=True)
m3.metric("Sharpe ratio", fmt_ratio(strat_row["Sharpe ratio"]),
          f"{strat_row['Sharpe ratio'] - bench_row['Sharpe ratio']:+.2f} vs {bench_short}",
          border=True)
m4.metric("Max drawdown", fmt_pct(strat_row["Max drawdown"]), pp_delta("Max drawdown"),
          border=True)

# --------------------------------------------------------------------------
# 4. Cumulative performance
# --------------------------------------------------------------------------
st.subheader("Cumulative performance (growth of 1)")
wealth = strategy.cumulative(returns[CHART_SERIES])
st.altair_chart(line_chart(wealth, "Growth of 1" + (" (log scale)" if log_scale else ""),
                           ".2f", log=log_scale), width="stretch")
st.caption(
    f"All series start at 1 in {month(wealth.index[0])}. The trend strategy and the "
    f"equal-weight benchmark are shown after {cost_bps} bp transaction costs; SPY is buy and hold."
)

# --------------------------------------------------------------------------
# 5. Performance measures
# --------------------------------------------------------------------------
st.subheader("Performance measures")
st.dataframe(format_table(table), width="stretch")
st.caption(
    f"Monthly simple returns, {period_txt} ({len(returns)} months). Return and volatility "
    "are annualised with × 12 and × √12 (arithmetic mean). Sharpe ratio = annualised mean "
    "excess return over the 3-month T-bill (FRED TB3MS) ÷ annualised volatility of excess "
    f"returns. Alpha and beta come from an OLS regression of monthly excess returns on the "
    f"excess returns of the benchmark ({benchmark}); alpha is annualised (× 12), beta is not. "
    "Information ratio = annualised mean active return ÷ tracking error against the same "
    "benchmark. Max drawdown = largest peak-to-trough loss of the growth-of-1 series. "
    f"Transaction costs of {cost_bps} bp per unit of one-way turnover are deducted from the "
    "trend strategy and the equal-weight benchmark; “gross” is the strategy before costs."
)

# --------------------------------------------------------------------------
# 6. Drawdowns and cash share
# --------------------------------------------------------------------------
left, right = st.columns(2)
with left:
    st.subheader("Drawdown")
    dd = pd.DataFrame({name: strategy.drawdown(returns[name]) for name in CHART_SERIES})
    st.altair_chart(line_chart(dd, "Loss from previous peak", ".0%", height=320),
                    width="stretch")
    st.caption("Decline of each portfolio from its previous high-water mark.")
with right:
    st.subheader("Share held in cash")
    st.altair_chart(cash_chart(detail[["cash"]]), width="stretch")
    st.caption(
        f"Average cash share: {detail['cash'].mean() * 100:.1f} %. "
        f"Average annual one-way turnover: "
        f"{detail['turnover'].mean() * strategy.PERIODS_PER_YEAR * 100:.0f} % of the portfolio."
    )

# --------------------------------------------------------------------------
# Current positioning (signal at the last month end)
# --------------------------------------------------------------------------
last = px_m.index[-1]
signal_now = strategy.trend_signal(px_m, sma_window).loc[last]
gap_now = (px_m / px_m.rolling(sma_window).mean() - 1).loc[last]
n_in = int(signal_now.sum())
st.subheader(f"Positioning after the {month(last)} signal")
st.dataframe(
    pd.DataFrame({
        "Asset class": [strategy.ASSET_NAMES[t] for t in strategy.TICKERS],
        f"Price vs {sma_window}-month average": [f"{gap_now[t] * 100:+.1f} %"
                                                  for t in strategy.TICKERS],
        "Signal": ["Above – invested" if signal_now[t] == 1 else "Below – in cash"
                   for t in strategy.TICKERS],
        "Weight next month": [fmt_pct(strategy.WEIGHT_PER_ASSET * signal_now[t])
                              for t in strategy.TICKERS],
    }, index=pd.Index(strategy.TICKERS, name="Ticker")),
    width="stretch",
)
st.caption(
    f"{n_in} of 5 assets are above their moving average, so "
    f"{n_in * strategy.WEIGHT_PER_ASSET * 100:.0f} % is invested and "
    f"{(1 - n_in * strategy.WEIGHT_PER_ASSET) * 100:.0f} % is in cash for the following month."
)

# --------------------------------------------------------------------------
# 7. Method and data
# --------------------------------------------------------------------------
with st.expander("Method and data"):
    st.markdown(
        f"""
**Assets.** Five exchange-traded funds, 20 % base weight each: SPY (US equities),
EFA (developed ex-US equities), IEF (US Treasuries 7–10 years), VNQ (US real estate),
DBC (commodities). Cash earns the 3-month US T-bill rate.

**Rule and timing.** At the end of month *t*, each asset's month-end price is compared
with the simple moving average of its last {sma_window} month-end prices. If the price is
above the average, the asset receives 20 % during month *t+1*; otherwise that 20 % is held
in cash. The signal is always lagged by one month, so every decision uses only
information that was available at the time (no look-ahead).

**Benchmarks.** (1) *Equal weight 5 assets*: the same five ETFs at 20 % each, rebalanced
monthly, without the trend filter. (2) *SPY*: buy and hold.

**Transaction costs.** {cost_bps} bp per unit of one-way turnover in the risky assets,
measured against the weights after market drift and including the initial purchase.
Applied to the trend strategy and to the equal-weight benchmark.

**Data.** Prices: adjusted close (dividends and splits) from Yahoo Finance via
`yfinance`, sampled at month end. Risk-free rate: 3-month Treasury bill, secondary market
rate (TB3MS) from FRED, Federal Reserve Bank of St. Louis, converted to a monthly return
with ÷ 100 ÷ 12. Data are downloaded from January 2006; the evaluation runs from
{month(eff_start)} to {month(returns.index[-1])} with monthly returns.

**Reference.** Faber, M. T. (2007). A Quantitative Approach to Tactical Asset Allocation.
*The Journal of Wealth Management*, 9(4), 69–79.

**Disclaimer.** Hypothetical backtest prepared for a university project (2270 Financial
Modeling, Nova SBE). Past performance does not predict future returns. This is not
investment advice.
"""
    )

# --------------------------------------------------------------------------
# 8. Download
# --------------------------------------------------------------------------
export = returns.assign(**{"Risk-free (TB3MS)": bt["rf"],
                           "Cash share": detail["cash"],
                           "One-way turnover": detail["turnover"]})
export.index.name = "Month end"
st.download_button(
    "Download monthly returns (CSV)",
    data=export.to_csv(float_format="%.8f").encode("utf-8"),
    file_name=f"trend_taa_sma{sma_window}_cost{cost_bps}bp_{eff_start:%Y%m}_{EVAL_END:%Y%m}.csv",
    mime="text/csv",
)
