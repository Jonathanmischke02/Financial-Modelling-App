"""
Streamlit app - Trend-Following Tactical Asset Allocation
(2270 Financial Modeling, Nova SBE - group assignment, optional app).

This file defines the page: inputs, layout and wording. Every return, risk and
performance measure is calculated in strategy.py, which holds the code of the group's
backtest notebook; this file only derives display figures from those results. The look
of the page lives in the ui package.

How the page works: the panel on the left holds the scenario (moving-average window,
transaction costs, start of the evaluation). Whenever the window or the costs differ from
the prospectus, the page also runs the prospectus settings over the same period and shows
them next to the scenario: a dashed line in the cumulative and drawdown charts and a small
change figure under each key figure. So every adjustment is visible as a difference, not
just as a new number. A later start alone keeps the prospectus rule over a shorter period.
"""

from __future__ import annotations

import os
import time

import pandas as pd
import streamlit as st

import strategy
from ui import charts, components, fresh, theme, tokens

# After a new version is deployed, this file is re-run but older copies of the imported
# modules can stay in memory. Bring them in step with the files before using them.
fresh.refresh(tokens, theme, charts, components, strategy, trust_first=(strategy,))

from ui.tokens import (BASELINE, BASELINE_COLOR, EQUAL_WEIGHT, GROSS, SERIES_COLORS,  # noqa: E402
                       SPY, STRATEGY)

st.set_page_config(page_title="Trend-Following TAA", layout="wide",
                   initial_sidebar_state="auto")
theme.apply_theme()
st.html(components.css())

# --------------------------------------------------------------------------
# Constants (display only)
# --------------------------------------------------------------------------
# measures of Table 1 (notebook section 13) that are shown as a percentage
PCT_ROWS = ["Average return p.a.", "Geometric return p.a. (CAGR)", "Volatility p.a.",
            "Alpha p.a. vs SPY", "Tracking error p.a. vs EW", "Maximum drawdown", "Worst month"]
RET, CAGR, VOL, SHARPE, MDD = ("Average return p.a.", "Geometric return p.a. (CAGR)",
                               "Volatility p.a.", "Sharpe ratio", "Maximum drawdown")

EVAL_START = pd.Timestamp(strategy.EVAL_START)
EVAL_END = pd.Timestamp(strategy.EVAL_END)
START_OPTIONS = list(pd.date_range(EVAL_START, "2020-12-01", freq="MS"))
DEFAULTS = {"sma": strategy.SMA_WINDOW, "cost": round(strategy.TC * 10_000),
            "start": START_OPTIONS[0]}
# quick scenarios: label -> inputs (the start always goes back to the prospectus start)
PRESETS = {
    "prospectus": ("Prospectus", {"sma": DEFAULTS["sma"], "cost": DEFAULTS["cost"]}),
    "fast": ("6 months", {"sma": 6, "cost": DEFAULTS["cost"]}),
    "slow": ("12 months", {"sma": 12, "cost": DEFAULTS["cost"]}),
    "costly": ("50 bp costs", {"sma": DEFAULTS["sma"], "cost": 50}),
}
NNBSP = " "     # narrow no-break space before "%"
MINUS = "−"     # true minus sign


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
def fmt_pct(x: float, digits: int = 1, signed: bool = False) -> str:
    if pd.isna(x):
        return "–"
    if abs(x) < 0.5 * 10 ** -(digits + 2):          # no "-0.0 %"
        x = 0.0
    return f"{x * 100:{'+' if signed else ''}.{digits}f}{NNBSP}%".replace("-", MINUS)


def fmt_ratio(x: float) -> str:
    if pd.isna(x):
        return "–"
    if abs(x) < 5e-3:                               # no "-0.00"
        x = 0.0
    return f"{x:.2f}".replace("-", MINUS)


def format_table(table: pd.DataFrame) -> pd.DataFrame:
    """All numbers as strings, as in Table 1 of the notebook: percent with one decimal,
    ratios with two, NaN as an en dash."""
    out = table.astype(object).copy()
    for row in table.index:
        out.loc[row] = table.loc[row].map(fmt_pct if row in PCT_ROWS else fmt_ratio)
    return out


def month(ts: pd.Timestamp) -> str:
    return pd.Timestamp(ts).strftime("%b %Y")


def change_text(now: float, before: float, percent: bool) -> str | None:
    """Difference to the prospectus settings for the small figure under a key figure.
    Taken between the two values as shown (rounded), so that it always matches them.
    Starts with an ASCII minus when negative, which Streamlit uses to pick the arrow."""
    if percent:
        diff = round(now * 100, 1) - round(before * 100, 1)
        return None if round(diff, 1) == 0 else f"{diff:+.1f} pp vs prospectus"
    diff = round(now, 2) - round(before, 2)
    return None if round(diff, 2) == 0 else f"{diff:+.2f} vs prospectus"


def costs_text(bps: int) -> str:
    """'after 10 bp transaction costs' or 'with no transaction costs'."""
    return "with no transaction costs" if bps == 0 else f"after {bps} bp transaction costs"


def set_inputs(values: dict) -> None:
    for key, value in values.items():
        st.session_state[key] = value


# --------------------------------------------------------------------------
# Scenario panel - the inputs the user can change
# --------------------------------------------------------------------------
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)

with st.sidebar:
    st.html(components.panel_title(
        "Scenario", "Change an input and every figure and chart on the page responds."))

    st.html(components.panel_label("Quick scenarios"))
    preset_cols = st.columns(2)
    for i, (name, (label, values)) in enumerate(PRESETS.items()):
        values = {**values, "start": DEFAULTS["start"]}
        active = all(st.session_state[k] == v for k, v in values.items())
        preset_cols[i % 2].button(label, key=f"preset_{name}", on_click=set_inputs,
                                  args=(values,), disabled=active, width="stretch")

    st.html(components.panel_label("Fine-tune"))
    sma_window = st.slider(
        "Moving-average window", min_value=3, max_value=12, step=1, key="sma",
        format="%d months",
        help="An asset is held only while its month-end price is above the simple "
             "moving average of its last N month-end prices. Faber (2007) uses 10 months.",
    )
    cost_bps = st.slider(
        "Transaction costs", min_value=0, max_value=50, step=5, key="cost",
        format="%d bp",
        help="Basis points per unit of turnover, charged whenever the signal moves an asset "
             "between the portfolio and cash. 10 bp = 0.10 % of the amount traded. The "
             "benchmarks are not charged.",
    )
    start = st.select_slider(
        "Start of evaluation", options=START_OPTIONS, format_func=month, key="start",
        help=f"The evaluation always ends in {month(EVAL_END)}.",
    )
    same_rule = sma_window == DEFAULTS["sma"] and cost_bps == DEFAULTS["cost"]
    is_default = same_rule and start == DEFAULTS["start"]
    st.button("Reset to prospectus", key="reset", on_click=set_inputs, args=(DEFAULTS,),
              disabled=is_default, width="stretch")
    st.caption("Prospectus: 10 months, 10 bp, from Jan 2007.")

# --------------------------------------------------------------------------
# Data and backtest
# --------------------------------------------------------------------------
try:
    px_m, tb3ms = load_data()
    bt = strategy.run_backtest(px_m, tb3ms, window=sma_window, tc=cost_bps / 10_000,
                               eval_start=start)
    table = strategy.performance_table(bt["R"], bt["rf_eval"])       # Table 1 of the notebook
    # comparison: the prospectus settings over the same period as the scenario
    base = None if same_rule else strategy.run_backtest(px_m, tb3ms, eval_start=bt["eval_start"])
    base_table = None if base is None else strategy.performance_table(base["R"], base["rf_eval"])
except Exception as exc:  # noqa: BLE001
    st.title("Trend-Following Tactical Asset Allocation")
    no_key = not (fred_api_key() or os.environ.get(strategy.FRED_KEY_NAME))
    if no_key and "No FRED API key" in str(exc):          # message raised by strategy.load_tb3ms
        st.error(
            f"No FRED API key found, so the T-bill rate cannot be downloaded. Add the line "
            f'`{strategy.FRED_KEY_NAME} = "your-key"` to the file `.streamlit/secrets.toml` '
            "and restart the app (see *Run locally* in the README). The hosted app at "
            "streamlit.app already has the key."
        )
    else:
        st.error(
            "The market data could not be loaded or processed. Yahoo Finance sometimes "
            "rate-limits cloud servers; please reload the page in a few minutes.\n\n"
            f"Details: {type(exc).__name__}: {exc}"
        )
    st.stop()

returns, eff_start = bt["R"], bt["eval_start"]
w_cash, turnover = bt["w_cash"], bt["turnover_eval"]
n_years = len(returns) / 12
period_txt = f"{month(eff_start)} – {month(returns.index[-1])}"
strat, bench = table[STRATEGY], table[EQUAL_WEIGHT]

growth = strategy.cumulative_performance(returns)
dd = strategy.drawdowns(growth)
if base is not None:
    base_growth = strategy.cumulative_performance(base["R"][[STRATEGY]])
    growth[BASELINE] = base_growth[STRATEGY]
    dd[BASELINE] = strategy.drawdowns(base_growth)[STRATEGY]

# --------------------------------------------------------------------------
# 1. App bar and status of the scenario
# --------------------------------------------------------------------------
st.html(components.topbar(
    "Trend-Following Tactical Asset Allocation",
    "Five asset classes, each held only while its trend is up",
    ["Nova SBE · 2270 Financial Modeling", "Group AE", "Hypothetical backtest"],
))

if not is_default:
    changed = []
    if sma_window != DEFAULTS["sma"]:
        changed.append(("Window", f"{sma_window} months", f"{DEFAULTS['sma']} months"))
    if cost_bps != DEFAULTS["cost"]:
        changed.append(("Costs", f"{cost_bps} bp", f"{DEFAULTS['cost']} bp"))
    if start != DEFAULTS["start"]:
        changed.append(("Start", month(start), month(DEFAULTS["start"])))
    st.html(components.changes(changed))
    if same_rule:
        st.info("You are viewing a variant of the prospectus strategy: the same rule over a "
                "shorter period.")
    else:
        st.info("You are viewing a variant of the prospectus strategy. The dashed line and the "
                "small change figures show the prospectus settings (10 months, 10 bp) over the "
                "same period.")
    if sma_window in (6, 8) and eff_start < pd.Timestamp("2007-02-01"):
        st.caption(
            "The notebook's window comparison (Table 5 of the prospectus) evaluates the windows "
            "6, 8, 10 and 12 months from Feb 2007, the first month in which a 12-month average "
            "exists. Set the start to Feb 2007 to see the same numbers; from Jan 2007 they "
            "differ slightly."
        )
if eff_start > start:
    st.caption(
        f"The evaluation starts in {month(eff_start)} instead of {month(start)}: a "
        f"{sma_window}-month moving average needs {sma_window} month-end prices of every "
        "asset before the first signal exists, and the prices start in Feb 2006 (DBC)."
    )

# --------------------------------------------------------------------------
# 2. Hero: the value of 1 and the cumulative performance (notebook Figure 1)
# --------------------------------------------------------------------------
final = growth.iloc[-1]
total_return = final[STRATEGY] - 1
peers = [
    {"name": STRATEGY, "note": "no costs" if cost_bps == 0 else f"after {cost_bps} bp costs",
     "value": f"{final[STRATEGY]:.2f}",
     "color": SERIES_COLORS[STRATEGY], "main": True},
    {"name": GROSS, "note": "before costs", "value": f"{final[GROSS]:.2f}",
     "color": SERIES_COLORS[GROSS]},
    {"name": EQUAL_WEIGHT, "note": "same assets, no filter", "value": f"{final[EQUAL_WEIGHT]:.2f}",
     "color": SERIES_COLORS[EQUAL_WEIGHT]},
    {"name": SPY, "note": "US equities", "value": f"{final[SPY]:.2f}", "color": SERIES_COLORS[SPY]},
]
if base is not None:
    peers.insert(1, {"name": BASELINE, "note": "10 months, 10 bp",
                     "value": f"{final[BASELINE]:.2f}", "color": BASELINE_COLOR, "dashed": True})

with st.container(key="card_hero"):
    left, right = st.columns([5, 9], gap="large")
    with left:
        st.html(components.hero(
            label=f"Value of USD 1 invested at the end of {month(growth.index[0])}",
            value=f"{final[STRATEGY]:.2f}",
            pills=[(f"{fmt_pct(total_return, 0, signed=True)} in total", "pos" if total_return >= 0 else "neg"),
                   (f"{fmt_pct(strat[CAGR])} p.a. (CAGR)", "flat")],
            sub=f"Strategy (net) at the end of {month(growth.index[-1])}, "
                f"{costs_text(cost_bps)}.",
            peers=peers,
        ))
    with right:
        st.html(components.head(
            "Cumulative performance",
            "All portfolios start at 1. Move the pointer over the chart to read each month; "
            "as in the notebook, a month is dated by its first day.",
        ))
        log_scale = st.toggle("Logarithmic axis", value=False,
                              help="Changes only how the vertical axis is drawn: on a logarithmic "
                                   "axis, equal distances are equal percentage changes. The "
                                   "returns themselves are always simple returns, compounded as "
                                   "in the notebook; the notebook's figure uses the linear axis.")
        st.altair_chart(charts.cumulative_chart(growth, log=log_scale), width="stretch", theme=None,
                        key="chart_cumulative")

# --------------------------------------------------------------------------
# 3. Key figures of the strategy after costs
# --------------------------------------------------------------------------
KEY_FIGURES = [  # label, measure, percent?, is a higher value better?
    ("Average return p.a.", RET, True, True),
    ("Volatility p.a.", VOL, True, False),
    ("Sharpe ratio", SHARPE, False, True),
    ("Maximum drawdown", MDD, True, False),
]
for column, (label, measure, percent, higher_is_better) in zip(st.columns(4), KEY_FIGURES):
    value = fmt_pct(strat[measure]) if percent else fmt_ratio(strat[measure])
    delta = None if base_table is None else change_text(strat[measure], base_table.loc[measure, STRATEGY], percent)
    if delta is None:
        if base_table is not None:
            note = "same as prospectus"
        else:
            note = "prospectus scenario" if is_default else "prospectus rule, shorter period"
        column.metric(label, value, note, delta_color="off", delta_arrow="off")
    else:
        column.metric(label, value, delta, delta_color="normal" if higher_is_better else "inverse")
if base_table is not None:
    st.caption(f"Strategy (net), {costs_text(cost_bps)}. Green means better than the prospectus settings, red "
               "means worse: a lower volatility or drawdown counts as better.")
else:
    st.caption(f"Strategy (net), {costs_text(cost_bps)}, {period_txt}.")

# --------------------------------------------------------------------------
# 4. Against the benchmarks | drawdowns (notebook Figure 2)
# --------------------------------------------------------------------------
def bars(measure: str, percent: bool) -> list[dict]:
    names = [(STRATEGY, STRATEGY), (EQUAL_WEIGHT, EQUAL_WEIGHT), (SPY, SPY)]
    largest = max(abs(table.loc[measure, key]) for key, _ in names) or 1.0
    return [{"name": label, "color": SERIES_COLORS[key], "main": key == STRATEGY,
             "text": fmt_pct(table.loc[measure, key]) if percent else fmt_ratio(table.loc[measure, key]),
             "share": abs(table.loc[measure, key]) / largest} for key, label in names]


col_compare, col_dd = st.columns([5, 7], gap="medium")
with col_compare:
    with st.container(key="card_compare"):
        st.html(components.head("Against the benchmarks", f"{period_txt}, {len(returns)} months."))
        st.html(components.compare([
            {"title": "Geometric return p.a. (CAGR)", "hint": "higher is better", "rows": bars(CAGR, True)},
            {"title": "Volatility p.a.", "hint": "lower is better", "rows": bars(VOL, True)},
            {"title": "Sharpe ratio", "hint": "higher is better", "rows": bars(SHARPE, False)},
            {"title": "Maximum drawdown", "hint": "lower is better", "rows": bars(MDD, True)},
        ]))
with col_dd:
    with st.container(key="card_drawdown"):
        st.html(components.head(
            "Drawdowns",
            "Loss of each portfolio since its previous high. The chips show the maximum "
            "drawdown.",
            chips=[(STRATEGY, fmt_pct(strat[MDD])), (EQUAL_WEIGHT, fmt_pct(bench[MDD]))],
        ))
        dd_columns = [EQUAL_WEIGHT, SPY, STRATEGY] + ([BASELINE] if base is not None else [])
        st.altair_chart(charts.drawdown_chart(-dd[dd_columns]), width="stretch", theme=None,
                        key="chart_drawdown")

# --------------------------------------------------------------------------
# 5. Calendar-year returns (notebook Figure 4)
# --------------------------------------------------------------------------
calendar = strategy.calendar_year_returns(returns)
# a later start can leave a part-year at the beginning: mark it and leave it out of the chips
months_per_year = returns.groupby(returns.index.year).size()
part_years = [y for y in calendar.index if months_per_year[y] < 12]
full = calendar.drop(index=part_years)[STRATEGY]
best_year, worst_year = full.idxmax(), full.idxmin()
calendar.index = [f"{y}*" if y in part_years else str(y) for y in calendar.index]
with st.container(key="card_calendar"):
    st.html(components.head(
        "Year by year",
        "Return of each calendar year. The strategy gives up part of the strong years and "
        "avoids most of the weak ones.",
        chips=[(f"Best year {best_year}", fmt_pct(full[best_year], signed=True)),
               (f"Worst year {worst_year}", fmt_pct(full[worst_year], signed=True)),
               ("Positive years", f"{int((full > 0).sum())} of {len(full)}")],
    ))
    st.altair_chart(charts.calendar_chart(calendar), width="stretch", theme=None, key="chart_calendar")
    for y in part_years:
        st.caption(f"\\* {y} is a part-year ({months_per_year[y]} "
                   f"{'month' if months_per_year[y] == 1 else 'months'}, from {month(eff_start)}). "
                   "It is left out of the best year, the worst year and the count of positive years.")

# --------------------------------------------------------------------------
# 6. Allocation over time (notebook Figure 3) and current positioning
# --------------------------------------------------------------------------
sma, signal = strategy.trend_signal(px_m, sma_window)
switches = (signal.diff().abs() > 0).loc[returns.index]   # a signal change = one switch
with st.container(key="card_allocation"):
    st.html(components.head(
        "Where the money was",
        "Share of the portfolio in each asset and in T-bills, month by month. Every asset is "
        "either at 20 % or in cash.",
        chips=[("Average in cash", fmt_pct(w_cash.mean(), 0)),
               ("Turnover per year", fmt_pct(turnover.mean() * 12, 0)),
               ("Signal switches per year", f"{switches.sum().sum() / n_years:.1f}")],
    ))
    st.altair_chart(charts.allocation_chart(bt["w"], w_cash, strategy.ASSETS), width="stretch", theme=None,
                    key="chart_allocation")

last = px_m.index[-1]
signal_now = signal.loc[last]
gap_now = (px_m / sma - 1).loc[last]              # distance of the price from its average
n_in = int(signal_now.sum())
if n_in == 0:
    holding_txt = (f"At the end of {month(last)}, no asset trades above its {sma_window}-month "
                   "average, so the whole portfolio is in cash.")
elif n_in == len(strategy.TICKERS):
    holding_txt = (f"At the end of {month(last)}, all 5 assets trade above their {sma_window}-month "
                   "average. Each of them is held at 20 %; nothing is in cash.")
else:
    verb = "trades" if n_in == 1 else "trade"
    held = "It is" if n_in == 1 else "Each of them is"
    its = "its" if n_in == 1 else "their"
    holding_txt = (f"At the end of {month(last)}, {n_in} of 5 assets {verb} above {its} "
                   f"{sma_window}-month average. {held} held at 20 %; the rest is in cash.")
with st.container(key="card_positions"):
    st.html(components.head(
        "What the strategy holds now",
        holding_txt,
        chips=[("Invested", f"{n_in * strategy.W_BASE * 100:.0f}{NNBSP}%"),
               ("In cash", f"{(1 - n_in * strategy.W_BASE) * 100:.0f}{NNBSP}%")],
    ))
    st.html(components.positions([
        {"ticker": tk, "name": strategy.ASSETS[tk], "gap": float(gap_now[tk]),
         "invested": bool(signal_now[tk] == 1),
         "weight": float(strategy.W_BASE * signal_now[tk])}
        for tk in strategy.TICKERS
    ]))

# --------------------------------------------------------------------------
# 7. All performance measures (notebook Table 1)
# --------------------------------------------------------------------------
with st.container(key="card_table"):
    st.html(components.head(
        "All performance measures",
        f"Table 1 of the notebook for this scenario, {period_txt}.",
    ))
    st.html(components.measures_table(
        format_table(table), highlight=STRATEGY,
        marks={STRATEGY: 1, "Tracking error p.a. vs EW": 2, "Information ratio vs EW": 2},
        footnotes=[f"{costs_text(cost_bps).capitalize()}. The other portfolios carry no costs.",
                   "EW = the equal-weight benchmark (Equal-weight 20%)."],
    ))

# --------------------------------------------------------------------------
# 8. Method and data, download
# --------------------------------------------------------------------------
with st.expander("Method and data"):
    st.markdown(
        f"""
**Assets.** Five exchange-traded funds, 20 % base weight each: SPY (US equities),
EFA (developed ex-US equities), IEF (US Treasuries 7-10y), VNQ (US real estate),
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
portfolio is exactly the weighted sum of the simple returns of its assets. Average return
and volatility are annualised with × 12 and × √12; CAGR is the geometric return per year.
Sharpe ratio = annualised mean excess return over the 3-month T-bill ÷ annualised
volatility of excess returns. Beta = covariance of the portfolio's and SPY's excess
returns ÷ variance of SPY's excess return (not annualised); alpha = mean excess return −
beta × SPY's mean excess return, annualised (× 12). Information ratio = annualised mean
active return ÷ tracking error against the equal-weight benchmark. Maximum drawdown =
largest peak-to-trough loss of the growth-of-1 series.

**Data.** Prices: monthly adjusted close (dividends and splits) from Yahoo Finance via
`yfinance`. Cash and risk-free rate: 3-month Treasury bill, secondary market rate (TB3MS)
from the FRED API, Federal Reserve Bank of St. Louis, converted to a monthly return with
÷ 100 ÷ 12; each month earns the rate of the previous month, which is known when the
month starts. Prices are downloaded from February 2006 to December 2025; the evaluation
runs from {month(eff_start)} to {month(returns.index[-1])} with monthly returns.

**Limitations.** This is a hypothetical backtest. It assumes that each trade is made at
the same month-end closing price that produced the signal; in practice the trade follows
after the close, and the notebook shows that the result is sensitive to this timing. The
five ETFs were chosen with hindsight. In the prospectus setting, the differences in
Sharpe ratio and alpha are not statistically significant at the 5 % level (notebook,
section 15). Other settings were not tested, so their differences are backtest results,
not proven outperformance.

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
    "Past performance does not predict future returns. This is not investment advice."
))
