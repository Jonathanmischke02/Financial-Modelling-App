"""
Streamlit app - Trend-Following Tactical Asset Allocation
(2270 Financial Modeling, Nova SBE - group assignment, optional app).

This file defines the page: inputs, layout and wording. Every number shown is
calculated in strategy.py, which holds the code of the group's backtest notebook,
copied unchanged; the look of the page lives in the ui package.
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
# measure in strategy.perf_stats -> column heading in the table (same order as Table 1
# of the notebook)
TABLE_COLUMNS = {
    "Average return p.a.": "Average return p.a.",
    "Geometric return p.a. (CAGR)": "CAGR",
    "Volatility p.a.": "Volatility p.a.",
    "Sharpe ratio": "Sharpe ratio",
    "Beta vs SPY": "Beta vs SPY",
    "Alpha p.a. vs SPY": "Alpha p.a. vs SPY",
    "Information ratio vs EW": "Info ratio vs EW",
    "Maximum drawdown": "Max drawdown",
}
PCT_COLUMNS = ["Average return p.a.", "Geometric return p.a. (CAGR)", "Volatility p.a.",
               "Alpha p.a. vs SPY", "Maximum drawdown"]
RET, VOL, SHARPE, MDD = ("Average return p.a.", "Volatility p.a.", "Sharpe ratio",
                         "Maximum drawdown")

EVAL_START = pd.Timestamp(strategy.EVAL_START)
EVAL_END = pd.Timestamp(strategy.EVAL_END)
START_OPTIONS = list(pd.date_range(EVAL_START, "2020-12-01", freq="MS"))
DEFAULTS = {"sma": strategy.SMA_WINDOW, "cost": round(strategy.TC * 10_000),
            "start": START_OPTIONS[0]}


# --------------------------------------------------------------------------
# Data (cached for 24 h so that Yahoo / FRED are queried at most once a day)
# --------------------------------------------------------------------------
def fred_api_key() -> str | None:
    """The group's FRED key from Streamlit's secrets (.streamlit/secrets.toml locally,
    the Secrets settings on Streamlit Cloud). Never stored in the repository. If there
    are no secrets, strategy.load_tb3ms falls back to the environment variable."""
    try:
        return st.secrets.get(strategy.FRED_KEY_NAME)
    except Exception:                              # noqa: BLE001 - no secrets file at all
        return None


@st.cache_data(ttl=24 * 3600, show_spinner="Downloading prices (Yahoo Finance) and T-bill rates (FRED) …")
def load_data() -> tuple[pd.DataFrame, pd.Series]:
    last_error: Exception | None = None
    for attempt in range(2):                       # one retry - Yahoo sometimes rate-limits
        try:
            return strategy.load_prices(), strategy.load_tb3ms(fred_api_key())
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


def fmt_pct(x: float, digits: int = 1) -> str:
    if pd.isna(x):
        return "–"
    if abs(x) < 0.5 * 10 ** -(digits + 2):          # no "-0.0 %"
        x = 0.0
    return f"{x * 100:.{digits}f}{NNBSP}%".replace("-", MINUS)


def fmt_ratio(x: float) -> str:
    if pd.isna(x):
        return "–"
    if abs(x) < 5e-3:                               # no "-0.00"
        x = 0.0
    return f"{x:.2f}".replace("-", MINUS)


def format_table(table: pd.DataFrame) -> pd.DataFrame:
    """Format all numbers as strings, as in Table 1 of the notebook: percent with one
    decimal, ratios with two, NaN as an en dash."""
    out = pd.DataFrame(index=table.index)
    for col, heading in TABLE_COLUMNS.items():
        out[heading] = table[col].map(fmt_pct if col in PCT_COLUMNS else fmt_ratio)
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
        help="Basis points per unit of turnover, charged whenever the signal moves an asset "
             "between the portfolio and cash. 10 bp = 0.10 % of the amount traded. The "
             "benchmarks are not charged.",
    )
    start = st.select_slider(
        "Start of evaluation", options=START_OPTIONS, value=DEFAULTS["start"],
        format_func=month, key="start",
        help=f"The evaluation always ends in {month(EVAL_END)}.",
    )
    is_default = (sma_window == DEFAULTS["sma"] and cost_bps == DEFAULTS["cost"]
                  and start == DEFAULTS["start"])
    st.button("Reset to prospectus defaults", on_click=reset_inputs, disabled=is_default,
              width="stretch")
    st.caption("Prospectus defaults: 10 months, 10 bp, Jan 2007. "
               "The prospectus is the group's written report on this strategy.")

# --------------------------------------------------------------------------
# Data and backtest
# --------------------------------------------------------------------------
try:
    px_m, tb3ms = load_data()
    bt = strategy.run_backtest(px_m, tb3ms, window=sma_window, tc=cost_bps / 10_000,
                               eval_start=start)
    # Table 1 of the notebook has the measures in rows; the page shows them in columns
    table = strategy.performance_table(bt["R"], bt["rf_eval"]).T
except Exception as exc:  # noqa: BLE001
    st.title("Trend-Following Tactical Asset Allocation")
    st.error(
        "The market data could not be loaded or processed. Yahoo Finance sometimes "
        "rate-limits cloud servers; please reload the page in a few minutes. The T-bill "
        "rate needs the FRED API key in the app's secrets.\n\n"
        f"Details: {type(exc).__name__}: {exc}"
    )
    st.stop()

returns, eff_start = bt["R"], bt["eval_start"]
w_cash, turnover = bt["w_cash"], bt["turnover_eval"]
n_years = len(returns) / 12
period_txt = f"{month(eff_start)} – {month(returns.index[-1])}"
# headline comparisons: the same five assets without the trend filter
strat_row, bench_row = table.loc[STRATEGY], table.loc[EQUAL_WEIGHT]
bench_short = "equal weight"
bench_name = "the equal-weight benchmark"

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
    st.success("Default assumptions – these numbers match the prospectus and the notebook. "
               f"{HOW_TO}")
else:
    changed = []
    if sma_window != DEFAULTS["sma"]:
        changed.append(f"{sma_window}-month moving average (prospectus: {DEFAULTS['sma']})")
    if cost_bps != DEFAULTS["cost"]:
        changed.append(f"{cost_bps} bp transaction costs (prospectus: {DEFAULTS['cost']} bp)")
    if start != DEFAULTS["start"]:
        changed.append(f"start {month(start)} (prospectus: {month(DEFAULTS['start'])})")
    st.info("You are viewing a variant of the prospectus strategy: " + "; ".join(changed) + ".")
if eff_start > start:
    st.caption(
        f"The evaluation starts in {month(eff_start)} instead of {month(start)}: a "
        f"{sma_window}-month moving average needs {sma_window} month-end prices of every "
        "asset before the first signal exists, and the prices start in Feb 2006 (DBC)."
    )

# --------------------------------------------------------------------------
# 3. Takeaway and headline metrics (strategy after costs vs chosen benchmark)
# --------------------------------------------------------------------------
dd_s, dd_b = strat_row[MDD], bench_row[MDD]          # positive numbers = losses
if dd_s < dd_b:
    headline = (f"The trend filter limited the worst loss to {fmt_pct(dd_s)}, "
                f"against {fmt_pct(dd_b)} for {bench_name}.")
else:
    headline = (f"The worst loss was {fmt_pct(dd_s)}, no better than "
                f"{fmt_pct(dd_b)} for {bench_name}.")
ret_gap = (strat_row[RET] - bench_row[RET]) * 100
ret_txt = (f"{abs(ret_gap):.1f} percentage points "
           f"{'more' if ret_gap >= 0 else 'less'} return per year")
st.html(components.takeaway(
    headline,
    f"It earned {ret_txt} ({fmt_pct(strat_row[RET])} against "
    f"{fmt_pct(bench_row[RET])}) with a volatility of "
    f"{fmt_pct(strat_row[VOL])} against "
    f"{fmt_pct(bench_row[VOL])}, after {cost_bps} bp transaction costs.",
))


def versus(value: str) -> str:
    return f"{value} {bench_short}"


m1, m2, m3, m4 = st.columns(4)
m1.metric("Average return p.a.", fmt_pct(strat_row[RET]),
          versus(fmt_pct(bench_row[RET])), delta_color="off", delta_arrow="off")
m2.metric("Volatility p.a.", fmt_pct(strat_row[VOL]),
          versus(fmt_pct(bench_row[VOL])), delta_color="off", delta_arrow="off")
m3.metric("Sharpe ratio", fmt_ratio(strat_row[SHARPE]),
          versus(fmt_ratio(bench_row[SHARPE])), delta_color="off", delta_arrow="off")
m4.metric("Maximum drawdown", fmt_pct(dd_s), versus(fmt_pct(dd_b)),
          delta_color="off", delta_arrow="off")
st.caption(f"Large figures: trend strategy after costs. Small figures: {bench_name}.")

# --------------------------------------------------------------------------
# 4. Cumulative performance
# --------------------------------------------------------------------------
wealth = strategy.cumulative_performance(returns[CHART_SERIES])
st.html(components.section(
    "01", "Cumulative performance (growth of 1)",
    f"Value of 1 invested at the end of {month(wealth.index[0])}; the first monthly return "
    f"is {month(eff_start)}. As in the notebook, each month is dated by its first day. Trend strategy after {cost_bps} bp transaction costs; the "
    "equal-weight benchmark and SPY carry no costs.",
))
log_scale = st.toggle("Logarithmic axis", value=False,
                      help="Changes only how the vertical axis is drawn: on a logarithmic "
                           "axis, equal distances are equal percentage changes. The "
                           "returns themselves are always simple returns, compounded as "
                           "in the notebook; the notebook's figure uses the linear axis.")
st.altair_chart(charts.cumulative_chart(wealth, log=log_scale), width="stretch")

# --------------------------------------------------------------------------
# 5. Performance measures
# --------------------------------------------------------------------------
st.html(components.section(
    "02", "Performance measures",
    f"Monthly returns, {period_txt} ({len(returns)} months). Beta and alpha are measured "
    "against SPY, the information ratio against the equal-weight benchmark.",
))
st.html(components.performance_table(format_table(table), highlight=STRATEGY,
                                     benchmarks=[EQUAL_WEIGHT, SPY]))
st.caption(
    "Annualised with × 12 (mean) and × √12 (volatility); CAGR is the geometric return per "
    "year. Alpha is annualised, beta is not. Maximum drawdown is shown as a positive loss. "
    f"Only “Strategy (net)” is after {cost_bps} bp transaction costs. All definitions are "
    "under Method and data at the end of the page."
)

# --------------------------------------------------------------------------
# 6. Drawdowns
# --------------------------------------------------------------------------
dd = -strategy.drawdowns(wealth)                     # the chart plots losses downwards
st.html(components.section(
    "03", "Drawdown",
    "Decline of each portfolio from its previous high-water mark.",
))
st.altair_chart(charts.drawdown_chart(dd), width="stretch")

# --------------------------------------------------------------------------
# 7. Allocation: what was held when, cash share, current positioning
# --------------------------------------------------------------------------
# as in the notebook (section 10): a change of the signal in a month of the evaluation
sma, signal = strategy.trend_signal(px_m, sma_window)
switches = (signal.diff().abs() > 0).loc[returns.index]   # a signal change = one switch
switches_per_year = switches.sum().sum() / n_years
st.html(components.section(
    "04", "Allocation over time",
    "Top: months in which each asset was held. Bottom: share of the portfolio in cash. "
    f"Average cash share: {fmt_pct(w_cash.mean(), 0)}. Average annual "
    f"turnover: {fmt_pct(turnover.mean() * 12, 0)} of "
    f"the portfolio, from {switches_per_year:.1f} signal switches per year (all five ETFs "
    "together).",
))
st.altair_chart(charts.allocation_chart(bt["w"], strategy.ASSETS), width="stretch")
st.altair_chart(charts.cash_chart(w_cash), width="stretch")

last = px_m.index[-1]
signal_now = signal.loc[last]
gap_now = (px_m / sma - 1).loc[last]              # distance of the price from its average
n_in = int(signal_now.sum())
st.html(components.section(
    "05", f"Positioning after the {month(last)} signal",
    f"{n_in} of 5 assets are above their {sma_window}-month average: "
    f"{n_in * strategy.W_BASE * 100:.0f}{NNBSP}% invested, "
    f"{(1 - n_in * strategy.W_BASE) * 100:.0f}{NNBSP}% in cash for the following month.",
))
st.html(components.signal_cards([
    {"ticker": tk, "name": strategy.ASSETS[tk], "gap": float(gap_now[tk]),
     "invested": bool(signal_now[tk] == 1),
     "weight": float(strategy.W_BASE * signal_now[tk])}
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

**Benchmarks.** (1) *Equal-weight 20%*: the same five ETFs at 20 % each, rebalanced
monthly, without the trend filter. It isolates the effect of the filter. (2) *SPY*: the US
equity market.

**Transaction costs.** {cost_bps} bp per unit of turnover, where turnover is the sum of
the absolute changes in the five ETF weights from one month to the next. Only the switches
caused by the signal are charged. The small trades that bring drifting weights back to
20 %, the initial purchase and T-bill trades are not charged, and the benchmarks carry no
costs.

**Performance measures.** Monthly simple returns, not log returns: the return of a
portfolio is exactly the weighted sum of the simple returns of its assets. Average return and volatility are
annualised with × 12 and × √12; CAGR is the geometric return per year. Sharpe ratio =
annualised mean excess return over the 3-month T-bill ÷ annualised volatility of excess
returns. Beta = covariance of the portfolio's and SPY's excess returns ÷ variance of SPY's
excess return (not annualised); alpha = mean excess return − beta × SPY's mean excess
return, annualised (× 12). Information ratio = annualised mean active return ÷ tracking
error against the equal-weight benchmark. Maximum drawdown = largest peak-to-trough loss
of the growth-of-1 series.

**Data.** Prices: monthly adjusted close (dividends and splits) from Yahoo Finance via
`yfinance`. Cash and risk-free rate: 3-month Treasury bill, secondary market rate (TB3MS)
from the FRED API, Federal Reserve Bank of St. Louis, converted to a monthly return with
÷ 100 ÷ 12; each month earns the rate of the previous month, which is known when the
month starts. Prices are downloaded from February 2006 to December 2025; the evaluation
runs from {month(eff_start)} to {month(returns.index[-1])} with monthly returns.

**Limitations.** This is a hypothetical backtest. It assumes that each trade is made at
the same month-end closing price that produced the signal; in practice the trade follows
after the close, and the notebook shows that the result is sensitive to this timing. The
five ETFs were chosen with hindsight. The differences in Sharpe ratio and the alpha are
not statistically significant at the 5 % level (notebook, section 15), so they are
"higher in this backtest", not a proven outperformance.

**Reference.** Faber, M. T. (2007). A Quantitative Approach to Tactical Asset Allocation.
*The Journal of Wealth Management*, 9(4), 69–79.
"""
    )

export = returns.assign(**{"Risk-free (TB3MS)": bt["rf_eval"],
                           "Cash share": w_cash,
                           "Turnover": turnover})
export.index.name = "Month (first day)"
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
