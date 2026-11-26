"""
Core logic for the Trend-Following Tactical Asset Allocation strategy
(2270 Financial Modeling, Nova SBE - group assignment).

This module is the single source of truth for all calculations.
The Streamlit app imports it; the Colab notebook must use the SAME functions
(copy them 1:1 into a notebook cell) so that every number matches.

Fixed group assumptions (see project plan, section 1 - do not change alone):
- Assets: SPY, EFA, IEF, VNQ, DBC, 20 % each when in trend, otherwise cash
- Signal: month-end adjusted close > simple moving average of the last
  SMA_WINDOW month-end closes (Faber, 2007); decided at end of month t,
  applied to the return of month t+1 (no look-ahead)
- Prices: adjusted close (dividends and splits) from Yahoo Finance (yfinance)
- Risk-free rate: FRED TB3MS (3-month T-bill, annualised %), converted with
  /100/12 and re-dated to the month end
- Evaluation: 2007-01-31 to 2026-10-31, monthly returns
- Primary benchmark (alpha, beta, IR): same 5 assets at 20 % each, no filter,
  rebalanced monthly. Secondary benchmark: SPY (buy and hold)
- Annualisation: mean x 12, volatility x sqrt(12), arithmetic mean;
  alpha/beta from OLS of excess returns; alpha annualised, beta not
- Transaction costs: COST_BPS per unit of one-way turnover in the risky
  assets, including turnover from weight drift within the month
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Parameters (defaults = the version reported in the prospectus)
# --------------------------------------------------------------------------
TICKERS = ["SPY", "EFA", "IEF", "VNQ", "DBC"]
ASSET_NAMES = {
    "SPY": "US equities",
    "EFA": "Developed ex-US equities",
    "IEF": "US Treasuries 7-10y",
    "VNQ": "US real estate (REITs)",
    "DBC": "Commodities",
}
WEIGHT_PER_ASSET = 0.20
SMA_WINDOW = 10            # months
COST_BPS = 10.0            # basis points per unit of one-way turnover
DOWNLOAD_START = "2006-01-01"   # DBC trades from Feb 2006
EVAL_START = "2007-01-31"
EVAL_END = "2026-10-31"
PERIODS_PER_YEAR = 12
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=TB3MS"


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
def load_prices(tickers=TICKERS, start=DOWNLOAD_START, end=EVAL_END) -> pd.DataFrame:
    """Month-end adjusted close prices from Yahoo Finance."""
    import yfinance as yf

    # yfinance treats `end` as exclusive -> add a few days
    end_excl = (pd.Timestamp(end) + pd.Timedelta(days=5)).strftime("%Y-%m-%d")
    raw = yf.download(list(tickers), start=start, end=end_excl,
                      auto_adjust=True, progress=False, threads=False)
    if raw is None or raw.empty:
        raise RuntimeError("No price data returned by Yahoo Finance "
                           "(rate limit or network problem). Try again later.")
    px = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    px = px.reindex(columns=list(tickers))
    px_m = px.resample("ME").last().loc[:end]

    # Yahoo sometimes fails for single tickers and returns NaN columns without
    # raising - never let incomplete data through.
    incomplete = [t for t in tickers
                  if px_m[t].isna().all()
                  or px_m[t].loc[px_m[t].first_valid_index():].isna().any()]
    if incomplete:
        raise RuntimeError("Incomplete price data from Yahoo Finance for "
                           f"{', '.join(incomplete)} (rate limit or network "
                           "problem). Try again later.")
    return px_m


def load_rf(start=DOWNLOAD_START, end=EVAL_END, url=FRED_URL) -> pd.Series:
    """Monthly risk-free return (decimal) from FRED TB3MS, dated at month end."""
    raw = pd.read_csv(url, index_col=0, parse_dates=True)
    tb3ms = pd.to_numeric(raw.iloc[:, 0], errors="coerce")
    return tb3ms_to_monthly(tb3ms).loc[start:end]


def tb3ms_to_monthly(tb3ms: pd.Series) -> pd.Series:
    """Annualised % (e.g. 4.5) -> monthly decimal return, index moved to month end.

    FRED dates monthly observations on the 1st of the month; prices are dated
    at the month end, so we shift the index to align both.
    """
    rf = tb3ms / 100 / PERIODS_PER_YEAR
    rf.index = pd.DatetimeIndex(rf.index) + pd.offsets.MonthEnd(0)
    rf.name = "rf"
    return rf


# --------------------------------------------------------------------------
# Signal and weights
# --------------------------------------------------------------------------
def trend_signal(px_m: pd.DataFrame, sma_window: int = SMA_WINDOW) -> pd.DataFrame:
    """1 if month-end price > SMA of the last `sma_window` month-end prices, else 0.
    NaN while the SMA is not yet defined (warm-up)."""
    sma = px_m.rolling(sma_window).mean()
    return (px_m > sma).astype(float).where(sma.notna())


def strategy_weights(px_m: pd.DataFrame, sma_window: int = SMA_WINDOW) -> pd.DataFrame:
    """Weights held DURING month t, decided with information up to the end of t-1."""
    return WEIGHT_PER_ASSET * trend_signal(px_m, sma_window).shift(1)


def equal_weights(px_m: pd.DataFrame) -> pd.DataFrame:
    """Benchmark: 20 % in each asset every month, no filter."""
    return pd.DataFrame(WEIGHT_PER_ASSET, index=px_m.index, columns=px_m.columns)


# --------------------------------------------------------------------------
# Backtest
# --------------------------------------------------------------------------
def portfolio_returns(weights: pd.DataFrame, rets: pd.DataFrame, rf: pd.Series,
                      cost_bps: float = 0.0) -> pd.DataFrame:
    """Monthly portfolio returns before and after transaction costs.

    weights: risky-asset weights held during each month (rest is cash at rf).
    Turnover at the start of month t = sum |w_t - drifted weights at end of t-1|;
    the first month counts the initial purchase. Costs are charged in month t.
    """
    w, r = weights.align(rets, join="inner")
    rf = rf.reindex(w.index)
    cash = 1 - w.sum(axis=1)
    gross = (w * r).sum(axis=1) + cash * rf

    drifted = (w * (1 + r)).div(1 + gross, axis=0)      # weights at end of month
    turnover = (w - drifted.shift(1)).abs().sum(axis=1)
    turnover.iloc[0] = w.iloc[0].abs().sum()             # initial purchase
    net = gross - turnover * cost_bps / 10_000

    return pd.DataFrame({"gross": gross, "net": net, "turnover": turnover,
                         "cash": cash})


def first_valid_month(px_m: pd.DataFrame, sma_window: int) -> pd.Timestamp:
    """First month in which every asset has a signal from the previous month-end."""
    w = strategy_weights(px_m, sma_window)
    return w.dropna().index[0]


def run_backtest(px_m: pd.DataFrame, rf: pd.Series, sma_window: int = SMA_WINDOW,
                 cost_bps: float = COST_BPS, start: str = EVAL_START,
                 end: str = EVAL_END) -> dict:
    """Run strategy and benchmarks over [start, end].

    Returns a dict with monthly returns (`returns`), strategy details (`detail`),
    weights and the effective start date (later than `start` if the SMA
    warm-up needs it).
    """
    rets = px_m.pct_change()
    eff_start = max(pd.Timestamp(start), first_valid_month(px_m, sma_window))
    period = slice(eff_start, pd.Timestamp(end))

    w_strat = strategy_weights(px_m, sma_window).loc[period]
    w_ew = equal_weights(px_m).loc[period]
    r = rets.loc[period]
    rf_p = rf.reindex(r.index)
    if rf_p.isna().any():
        raise ValueError("Risk-free rate missing for some months - check alignment.")
    if r.isna().any().any() or w_strat.isna().any().any():
        raise ValueError("Missing prices or signals in the evaluation period.")

    strat = portfolio_returns(w_strat, r, rf_p, cost_bps)
    ew = portfolio_returns(w_ew, r, rf_p, cost_bps)

    returns = pd.DataFrame({
        "Trend strategy": strat["net"],
        "Trend strategy (gross)": strat["gross"],
        "Equal weight 5 assets": ew["net"],
        "SPY": r["SPY"],
    })
    return {"returns": returns, "rf": rf_p, "detail": strat, "weights": w_strat,
            "eff_start": eff_start}


# --------------------------------------------------------------------------
# Performance measures
# --------------------------------------------------------------------------
def cumulative(r: pd.Series | pd.DataFrame) -> pd.Series | pd.DataFrame:
    """Growth of 1, with a starting value of 1 one month before the first return."""
    wealth = (1 + r).cumprod()
    start_idx = r.index[0] - pd.offsets.MonthEnd(1)
    if isinstance(r, pd.Series):
        first = pd.Series([1.0], index=[start_idx], name=r.name)
    else:
        first = pd.DataFrame([[1.0] * r.shape[1]], index=[start_idx], columns=r.columns)
    return pd.concat([first, wealth])


def drawdown(r: pd.Series) -> pd.Series:
    wealth = cumulative(r)
    return wealth / wealth.cummax() - 1


def perf_stats(r: pd.Series, bench: pd.Series, rf: pd.Series) -> dict:
    """Annualised performance measures of r relative to bench."""
    k = PERIODS_PER_YEAR
    ex = r - rf
    bex = bench - rf
    beta, alpha = np.polyfit(bex.values, ex.values, 1)   # OLS: ex = alpha + beta*bex
    active = r - bench
    te = active.std() * np.sqrt(k)
    return {
        "Ann. return": r.mean() * k,
        "Ann. volatility": r.std() * np.sqrt(k),
        "Sharpe ratio": ex.mean() * k / (ex.std() * np.sqrt(k)),
        "Alpha (ann.)": alpha * k,
        "Beta": beta,
        "Information ratio": active.mean() * k / te if te > 1e-12 else np.nan,
        "Max drawdown": drawdown(r).min(),
    }


def stats_table(bt: dict, benchmark: str = "Equal weight 5 assets") -> pd.DataFrame:
    """Performance table for all series relative to the chosen benchmark."""
    rets, rf = bt["returns"], bt["rf"]
    rows = {name: perf_stats(rets[name], rets[benchmark], rf) for name in rets.columns}
    table = pd.DataFrame(rows).T
    # alpha / beta / IR of the benchmark against itself are not meaningful
    table.loc[benchmark, ["Alpha (ann.)", "Beta", "Information ratio"]] = np.nan
    return table
