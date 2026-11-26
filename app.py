"""
Streamlit app - Trend-Following Tactical Asset Allocation
(2270 Financial Modeling, Nova SBE - group assignment, optional app).

This file defines the page: inputs, layout and wording. Every number shown is
calculated in strategy.py (the same module the group's notebook uses); the look
of the page lives in the ui package.
"""

from __future__ import annotations

import time

import pandas as pd
import streamlit as st

import strategy
from ui import charts, components, theme
from ui.tokens import CHART_SERIES, EQUAL_WEIGHT, SPY, STRATEGY

st.set_page_config(page_title="Trend-Following TAA", layout="wide")
theme.apply_theme()
st.html(components.css())

# --------------------------------------------------------------------------
# Constants (display only)
# --------------------------------------------------------------------------
PCT_COLUMNS = ["Ann. return", "Ann. volatility", "Alpha (ann.)", "Max drawdown"]
TABLE_COLUMNS = ["Ann. return", "Ann. volatility", "Sharpe ratio", "Alpha (ann.)",
                 "Beta", "Information ratio", "Max drawdown"]

EVAL_START = pd.Timestamp(strategy.EVAL_START)
EVAL_END = pd.Timestamp(strategy.EVAL_END)
START_OPTIONS = list(pd.date_range(EVAL_START, "2021-12-31", freq="ME"))
DEFAULTS = {"sma": strategy.SMA_WINDOW, "cost": int(strategy.COST_BPS),
            "start": START_OPTIONS[0], "benchmark": EQUAL_WEIGHT}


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
NNBSP = "\u202f"     # narrow no-break space before "%": never wraps, not a full mono cell
MINUS = "\u2212"     # true minus sign


def fmt_pct(x: float, digits: int = 2) -> str:
    if pd.isna(x):
        return "–"
    return f"{x * 100:.{digits}f}{NNBSP}%".replace("-", MINUS)


def fmt_ratio(x: float) -> str:
    return "–" if pd.isna(x) else f"{x:.2f}".replace("-", MINUS)


def format_table(table: pd.DataFrame) -> pd.DataFrame:
    """Format all numbers as strings (percent / ratio with 2 decimals, NaN as an en dash)."""
    out = pd.DataFrame(index=table.index)
    for col in TABLE_COLUMNS:
        out[col] = table[col].map(fmt_pct if col in PCT_COLUMNS else fmt_ratio)
    return out


def month(ts: pd.Timestamp) -> str:
    return pd.Timestamp(ts).strftime("%b %Y")


def reset_inputs() -> None:
    for key, value in DEFAULTS.items():
        st.session_state[key] = value


# --------------------------------------------------------------------------
# Sidebar - assumptions the user can change
# --------------------------------------------------------------------------
with st.sidebar:
    st.header("Assumptions")
    st.caption("Change an assumption and every number and chart on the page updates.")
    sma_window = st.slider(
        "Moving-average window", min_value=3, max_value=12,
        value=DEFAULTS["sma"], step=1, key="sma",
        format="%d months",
        help="An asset is held only while its month-end price is above the simple "
             "moving average of its last N month-end prices. Faber (2007) uses 10 months.",
    )
    cost_bps = st.slider(
        "Transaction costs", min_value=0, max_value=50,
        value=DEFAULTS["cost"], step=5, key="cost",
        format="%d bp",
        help="Basis points per unit of one-way turnover in the risky assets, charged to the "
             "strategy and to the equal-weight benchmark. 10 bp = 0.10 % of the amount traded.",
    )
    start = st.select_slider(
        "Start of evaluation", options=START_OPTIONS, value=DEFAULTS["start"],
        format_func=month, key="start",
        help=f"The evaluation always ends in {month(EVAL_END)}.",
    )
    benchmark = st.radio(
        "Benchmark", [EQUAL_WEIGHT, SPY],
        key="benchmark",
        help="Used for alpha, beta, the information ratio and the comparisons at the top. "
             "The equal-weight benchmark holds the same five assets without the trend "
             "filter, so it isolates the effect of the filter.",
    )
    is_default = (sma_window == DEFAULTS["sma"] and cost_bps == DEFAULTS["cost"]
                  and start == DEFAULTS["start"] and benchmark == DEFAULTS["benchmark"])
    st.button("Reset to prospectus defaults", on_click=reset_inputs, disabled=is_default,
              width="stretch")
    st.caption("Prospectus defaults: 10 months, 10 bp, Jan 2007, equal-weight benchmark. "
               "The prospectus is the group's written report on this strategy.")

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
period_txt = f"{month(eff_start)} – {month(returns.index[-1])}"
strat_row, bench_row = table.loc[STRATEGY], table.loc[benchmark]
bench_short = "equal weight" if benchmark == EQUAL_WEIGHT else "SPY"
bench_name = "the equal-weight benchmark" if benchmark == EQUAL_WEIGHT else "SPY"

# --------------------------------------------------------------------------
# 1. Masthead
# --------------------------------------------------------------------------
st.html(components.masthead(
    kicker="Nova SBE · 2270 Financial Modeling · Hypothetical backtest",
    title="Trend-Following Tactical Asset Allocation",
    lede=(
        "A rules-based portfolio of five asset classes. At every month end, an asset stays "
        "in the portfolio only while its price is above its moving average; otherwise its "
        "share waits in cash at the T-bill rate. Built for <strong>pension funds and "
        "endowments</strong>: long-horizon investors for whom deep drawdowns damage funding "
        "ratios and payouts, and who need a transparent, mechanical rule."
    ),
    facts=[
        ("Universe", "5 ETFs, 20 % each: SPY · EFA · IEF · VNQ · DBC"),
        ("Signal", f"Price above {sma_window}-month moving average"),
        ("Rebalancing", "Monthly, decided one month ahead"),
        ("Cash", "3-month US T-bill"),
        ("Period", period_txt),
    ],
))

# --------------------------------------------------------------------------
# 2. Default vs variant
# --------------------------------------------------------------------------
HOW_TO = "Change them in the Assumptions panel on the left (» at the top left on a phone)."
if is_default:
    st.success(f"Default assumptions – these numbers match the prospectus. {HOW_TO}")
else:
    changed = []
    if sma_window != DEFAULTS["sma"]:
        changed.append(f"{sma_window}-month moving average (prospectus: {DEFAULTS['sma']})")
    if cost_bps != DEFAULTS["cost"]:
        changed.append(f"{cost_bps} bp transaction costs (prospectus: {DEFAULTS['cost']} bp)")
    if start != DEFAULTS["start"]:
        changed.append(f"start {month(start)} (prospectus: {month(DEFAULTS['start'])})")
    if benchmark != DEFAULTS["benchmark"]:
        changed.append(f"benchmark {benchmark} (prospectus: {DEFAULTS['benchmark']})")
    st.info("You are viewing a variant of the prospectus strategy: " + "; ".join(changed) + ".")
if eff_start > start:
    st.caption(
        f"The evaluation starts in {month(eff_start)} instead of {month(start)}: a "
        f"{sma_window}-month moving average needs {sma_window} month-end prices of every "
        "asset before the first signal exists (DBC starts trading in Feb 2006)."
    )

# --------------------------------------------------------------------------
# 3. Takeaway and headline metrics (strategy after costs vs chosen benchmark)
# --------------------------------------------------------------------------
dd_s, dd_b = strat_row["Max drawdown"], bench_row["Max drawdown"]
if dd_s > dd_b:
    headline = (f"The trend filter limited the worst loss to {fmt_pct(-dd_s, 1)}, "
                f"against {fmt_pct(-dd_b, 1)} for {bench_name}.")
else:
    headline = (f"The worst loss was {fmt_pct(-dd_s, 1)}, no better than "
                f"{fmt_pct(-dd_b, 1)} for {bench_name}.")
ret_gap = (strat_row["Ann. return"] - bench_row["Ann. return"]) * 100
ret_txt = (f"{abs(ret_gap):.1f} percentage points "
           f"{'more' if ret_gap >= 0 else 'less'} return per year")
st.html(components.takeaway(
    headline,
    f"It earned {ret_txt} ({fmt_pct(strat_row['Ann. return'], 1)} against "
    f"{fmt_pct(bench_row['Ann. return'], 1)}) with a volatility of "
    f"{fmt_pct(strat_row['Ann. volatility'], 1)} against "
    f"{fmt_pct(bench_row['Ann. volatility'], 1)}, after {cost_bps} bp transaction costs.",
))


def versus(value: str) -> str:
    return f"{value} {bench_short}"


m1, m2, m3, m4 = st.columns(4)
m1.metric("Ann. return", fmt_pct(strat_row["Ann. return"]),
          versus(fmt_pct(bench_row["Ann. return"])), delta_color="off", delta_arrow="off")
m2.metric("Ann. volatility", fmt_pct(strat_row["Ann. volatility"]),
          versus(fmt_pct(bench_row["Ann. volatility"])), delta_color="off", delta_arrow="off")
m3.metric("Sharpe ratio", fmt_ratio(strat_row["Sharpe ratio"]),
          versus(fmt_ratio(bench_row["Sharpe ratio"])), delta_color="off", delta_arrow="off")
m4.metric("Max drawdown", fmt_pct(dd_s), versus(fmt_pct(dd_b)),
          delta_color="off", delta_arrow="off")
st.caption(f"Large figures: trend strategy after costs. Small figures: {bench_name}.")

# --------------------------------------------------------------------------
# 4. Cumulative performance
# --------------------------------------------------------------------------
wealth = strategy.cumulative(returns[CHART_SERIES])
st.html(components.section(
    "01", "Cumulative performance (growth of 1)",
    f"Value of 1 invested at the end of {month(wealth.index[0])}; the first monthly return "
    f"is {month(eff_start)}. Trend strategy and equal-weight benchmark after {cost_bps} bp "
    "transaction costs; SPY is buy and hold.",
))
log_scale = st.toggle("Logarithmic scale", value=True,
                      help="On a log scale, equal vertical distances are equal percentage "
                           "changes, so early and late years are comparable.")
st.altair_chart(charts.cumulative_chart(wealth, log=log_scale), width="stretch")

# --------------------------------------------------------------------------
# 5. Performance measures
# --------------------------------------------------------------------------
st.html(components.section(
    "02", "Performance measures",
    f"Monthly returns, {period_txt} ({len(returns)} months). Alpha, beta and information "
    f"ratio are measured against {bench_name}.",
))
st.html(components.performance_table(format_table(table), highlight=STRATEGY,
                                     benchmark=benchmark))
st.caption(
    "Annualised with × 12 (mean) and × √12 (volatility). Alpha is annualised, beta is not. "
    f"After {cost_bps} bp transaction costs, except “gross” and SPY. All definitions are "
    "under Method and data at the end of the page."
)

# --------------------------------------------------------------------------
# 6. Drawdowns
# --------------------------------------------------------------------------
dd = pd.DataFrame({name: strategy.drawdown(returns[name]) for name in CHART_SERIES})
st.html(components.section(
    "03", "Drawdown",
    "Decline of each portfolio from its previous high-water mark.",
))
st.altair_chart(charts.drawdown_chart(dd), width="stretch")

# --------------------------------------------------------------------------
# 7. Allocation: what was held when, cash share, current positioning
# --------------------------------------------------------------------------
st.html(components.section(
    "04", "Allocation over time",
    "Top: months in which each asset was held. Bottom: share of the portfolio in cash. "
    f"Average cash share: {fmt_pct(detail['cash'].mean(), 1)}. Average annual one-way "
    f"turnover: {fmt_pct(detail['turnover'].mean() * strategy.PERIODS_PER_YEAR, 0)} of "
    "the portfolio.",
))
st.altair_chart(charts.allocation_chart(bt["weights"], strategy.ASSET_NAMES), width="stretch")
st.altair_chart(charts.cash_chart(detail["cash"]), width="stretch")

last = px_m.index[-1]
signal_now = strategy.trend_signal(px_m, sma_window).loc[last]
gap_now = (px_m / px_m.rolling(sma_window).mean() - 1).loc[last]
n_in = int(signal_now.sum())
st.html(components.section(
    "05", f"Positioning after the {month(last)} signal",
    f"{n_in} of 5 assets are above their {sma_window}-month average: "
    f"{n_in * strategy.WEIGHT_PER_ASSET * 100:.0f}{NNBSP}% invested, "
    f"{(1 - n_in * strategy.WEIGHT_PER_ASSET) * 100:.0f}{NNBSP}% in cash for the following month.",
))
st.html(components.signal_cards([
    {"ticker": tk, "name": strategy.ASSET_NAMES[tk], "gap": float(gap_now[tk]),
     "invested": bool(signal_now[tk] == 1),
     "weight": float(strategy.WEIGHT_PER_ASSET * signal_now[tk])}
    for tk in strategy.TICKERS
]))

# --------------------------------------------------------------------------
# 8. Method and data, download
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

**Performance measures.** Monthly simple returns. Return and volatility are annualised
with × 12 and × √12 (arithmetic mean). Sharpe ratio = annualised mean excess return over
the 3-month T-bill ÷ annualised volatility of excess returns. Alpha and beta come from an
OLS regression of monthly excess returns on the excess returns of the chosen benchmark;
alpha is annualised (× 12), beta is not. Information ratio = annualised mean active return
÷ tracking error against the same benchmark. Maximum drawdown = largest peak-to-trough
loss of the growth-of-1 series.

**Data.** Prices: adjusted close (dividends and splits) from Yahoo Finance via
`yfinance`, sampled at month end. Risk-free rate: 3-month Treasury bill, secondary market
rate (TB3MS) from FRED, Federal Reserve Bank of St. Louis, converted to a monthly return
with ÷ 100 ÷ 12. Data are downloaded from January 2006; the evaluation runs from
{month(eff_start)} to {month(returns.index[-1])} with monthly returns.

**Reference.** Faber, M. T. (2007). A Quantitative Approach to Tactical Asset Allocation.
*The Journal of Wealth Management*, 9(4), 69–79.
"""
    )

export = returns.assign(**{"Risk-free (TB3MS)": bt["rf"],
                           "Cash share": detail["cash"],
                           "One-way turnover": detail["turnover"]})
export.index.name = "Month end"
st.download_button(
    "Download monthly returns (CSV)",
    data=export.to_csv(float_format="%.8f").encode("utf-8"),
    file_name=f"trend_taa_sma{sma_window}_cost{cost_bps}bp_{eff_start:%Y%m}_{EVAL_END:%Y%m}.csv",
    mime="text/csv", icon=":material/download:",
)

st.html(components.footer(
    "Hypothetical backtest prepared for a university project (2270 Financial Modeling, "
    "Nova SBE). Past performance does not predict future returns. This is not investment "
    "advice."
))
