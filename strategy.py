"""
Core logic for the Trend-Following Tactical Asset Allocation strategy
(2270 Financial Modeling, Nova SBE - group assignment, Moodle group AE).

This module is the single source of truth for every number the Streamlit app
shows. It follows the group's backtest notebook step by step (the notebook
sections are named in the comments), so that with the default inputs the app
reproduces Table 1 of the notebook and the prospectus.

Assumptions (all taken from the notebook):
- Assets: SPY, EFA, IEF, VNQ, DBC, 20 % each when in trend, otherwise T-bills
- Prices: monthly adjusted close (splits and dividends) from Yahoo Finance,
  downloaded with interval="1mo" from Feb 2006 to Dec 2025
- Evaluation: January 2007 to December 2025 (228 months), monthly simple returns
- Signal: month-end price > simple moving average of the last SMA_WINDOW
  month-end prices (Faber, 2007); the signal of month t is traded for month
  t + LAG (no look-ahead)
- Cash and risk-free rate: FRED TB3MS (3-month T-bill, % p.a.) through the
  FRED API, / 100 / 12, using the rate of the PREVIOUS month (known at the
  start of the month)
- Transaction costs: COST_BPS per unit of turnover, turnover = sum |w_t - w_t-1|
  over the five ETFs. Only switches caused by the signal are charged; the
  initial purchase, the small rebalancing trades and the benchmarks are not
- Benchmarks: (1) the same five ETFs at 20 % each without the filter,
  rebalanced monthly; (2) SPY
- Performance measures: mean x 12, volatility x sqrt(12); beta and alpha
  against SPY on excess returns (alpha annualised, beta not); information
  ratio against the equal-weight benchmark

Dates: as in the notebook, every month is labelled by its FIRST day. The row
2008-10-01 holds the price at the end of October 2008 and the return of
October 2008.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Parameters (defaults = the version reported in the notebook and prospectus)
# --------------------------------------------------------------------------
ASSET_NAMES = {
    "SPY": "US equities",
    "EFA": "Developed ex-US equities",
    "IEF": "US Treasuries 7-10y",
    "VNQ": "US real estate (REITs)",
    "DBC": "Commodities",
}
TICKERS = list(ASSET_NAMES)

DATA_START = "2006-02-01"   # first month with data for all five ETFs (DBC: 3 Feb 2006)
DATA_END = "2026-01-01"     # exclusive in yfinance -> last month = Dec 2025
EVAL_START = "2007-01-01"   # first month of the evaluation
EVAL_END = "2025-12-01"     # last month of the evaluation

SMA_WINDOW = 10             # moving-average window in months
WEIGHT_PER_ASSET = 0.20     # weight of each asset when its trend is positive
LAG = 1                     # signal of month t is traded for month t+1
COST_BPS = 10.0             # 0.10 % cost per unit of turnover

PERIODS_PER_YEAR = 12
RF_SERIES = "TB3MS"         # 3-month T-bill rate, monthly, % p.a.
RF_START = "2006-01-01"
FRED_KEY_NAME = "FRED_API_KEY"   # name of the secret / environment variable with the key

# Portfolio names (same as in the notebook)
STRATEGY_NET = "Strategy (net)"
STRATEGY_GROSS = "Strategy (gross)"
EQUAL_WEIGHT = "Equal-weight 20%"
MARKET = "SPY"


# --------------------------------------------------------------------------
# Data (notebook sections 2, 3 and 5)
# --------------------------------------------------------------------------
def load_prices(tickers=TICKERS, start=DATA_START, end=DATA_END) -> pd.DataFrame:
    """Monthly adjusted close prices from Yahoo Finance.

    Yahoo labels a monthly bar with the first day of the month, but its close
    is the price on the last trading day of that month. We keep that label.
    """
    import yfinance as yf

    raw = yf.download(list(tickers), start=start, end=end, interval="1mo",
                      auto_adjust=True, progress=False, threads=False)
    if raw is None or raw.empty:
        raise RuntimeError("No price data returned by Yahoo Finance "
                           "(rate limit or network problem). Try again later.")
    px = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    px = px.reindex(columns=list(tickers))
    if px.index.tz is not None:
        px.index = px.index.tz_localize(None)
    px.index = px.index.to_period("M").to_timestamp()    # first day of the month, as FRED
    px.index.name = "Date"
    if not px.index.is_unique:
        raise RuntimeError("Duplicate months in the price data from Yahoo Finance. "
                           "Try again later.")

    # Yahoo sometimes fails for single tickers and returns NaN columns without
    # raising - never let incomplete data through.
    incomplete = [t for t in tickers
                  if px[t].isna().all()
                  or px[t].loc[px[t].first_valid_index():].isna().any()]
    if incomplete:
        raise RuntimeError("Incomplete price data from Yahoo Finance for "
                           f"{', '.join(incomplete)} (rate limit or network "
                           "problem). Try again later.")
    return px


def load_tb3ms(api_key: str | None = None, start=RF_START, end=EVAL_END) -> pd.Series:
    """TB3MS (3-month T-bill rate, % p.a.) from the FRED API, as in the notebook.

    The key is the group's own free, read-only FRED key. It is NOT stored in the
    repository: pass it in, or set the environment variable FRED_API_KEY (the app
    reads it from Streamlit's secrets).
    """
    api_key = api_key or os.environ.get(FRED_KEY_NAME)
    if not api_key:
        raise RuntimeError(f"No FRED API key found. Set {FRED_KEY_NAME} in "
                           ".streamlit/secrets.toml (local) or in the app's Secrets "
                           "settings (Streamlit Cloud).")
    from fredapi import Fred

    tb3ms = Fred(api_key=api_key).get_series(RF_SERIES, observation_start=start,
                                             observation_end=end)
    tb3ms.index = tb3ms.index.to_period("M").to_timestamp()   # same monthly labels as prices
    tb3ms.name = RF_SERIES
    return tb3ms


def monthly_rf(tb3ms: pd.Series, index: pd.Index) -> pd.Series:
    """TB3MS in % p.a. (e.g. 4.5) -> monthly cash return on the months of `index`.

    The return of month t uses the rate of month t-1 (notebook sections 5 and 6):
    a T-bill bought at the start of the month earns the rate known at that moment.
    """
    rf_annual = tb3ms.reindex(index)                 # same months as prices, in % p.a.
    rf = rf_annual.shift(1) / 100 / PERIODS_PER_YEAR
    rf.name = "rf"
    return rf


# --------------------------------------------------------------------------
# Signal and weights (notebook sections 7 and 8)
# --------------------------------------------------------------------------
def trend_signal(px_m: pd.DataFrame, sma_window: int = SMA_WINDOW) -> pd.DataFrame:
    """1 if the month-end price is above its moving average, 0 if not,
    NaN while the average is not yet defined (warm-up)."""
    sma = px_m.rolling(window=sma_window).mean()
    return (px_m > sma).astype(int).where(sma.notna())


def strategy_weights(px_m: pd.DataFrame, sma_window: int = SMA_WINDOW,
                     lag: int = LAG) -> pd.DataFrame:
    """Weight of each ETF held DURING month t: 20 % x signal at the end of month t - lag."""
    return WEIGHT_PER_ASSET * trend_signal(px_m, sma_window).shift(lag)


def first_valid_month(px_m: pd.DataFrame, sma_window: int = SMA_WINDOW,
                      lag: int = LAG) -> pd.Timestamp:
    """First month in which every ETF has a weight (no silent cash before that)."""
    return strategy_weights(px_m, sma_window, lag).dropna().index[0]


# --------------------------------------------------------------------------
# Backtest (notebook sections 6-10)
# --------------------------------------------------------------------------
def run_strategy(prices, rf, window=SMA_WINDOW, lag=LAG, tc=COST_BPS / 10_000, w_base=None,
                 eval_start=None):
    """The notebook's run_strategy (section 15), copied unchanged: sections 6-10 in one
    function. Returns monthly net returns, gross returns and weights.
    If eval_start is given, stops with an error when a weight is missing from eval_start to EVAL_END."""
    w_base = 1 / prices.shape[1] if w_base is None else w_base   # 20% for five ETFs
    rets = prices / prices.shift(1) - 1                            # Section 6
    sma = prices.rolling(window=window).mean()                     # Section 7
    signal = (prices > sma).astype(int).where(sma.notna())
    w = w_base * signal.shift(lag)                                 # Section 8
    if eval_start is not None:                                     # no silent cash: every weight must exist
        missing = w.loc[eval_start:EVAL_END].isna().any(axis=1)
        assert not missing.any(), (f'window={window}, lag={lag}: no signal yet in '
                                   f'{missing[missing].index[0]:%b %Y} - start the evaluation later')
    w_cash = 1 - w.sum(axis=1)
    gross = (w * rets).sum(axis=1) + w_cash * rf                   # Section 9
    net = gross - w.diff().abs().sum(axis=1) * tc                  # Section 10
    return net, gross, w


def run_backtest(px_m: pd.DataFrame, tb3ms: pd.Series, sma_window: int = SMA_WINDOW,
                 cost_bps: float = COST_BPS, start: str = EVAL_START,
                 end: str = EVAL_END, lag: int = LAG) -> dict:
    """Run the strategy and both benchmarks and cut them to [start, end].

    `px_m`: monthly prices, `tb3ms`: T-bill rate in % p.a. (both labelled by the
    first day of the month).

    Returns a dict with the monthly returns (`returns`), the cash return (`rf`),
    strategy details (`detail`: gross, net, turnover, cash weight), the weights
    and the effective start (later than `start` if the moving average needs
    more months before the first signal exists).
    """
    rf_m = monthly_rf(tb3ms, px_m.index)                     # cash return per month
    rets = px_m / px_m.shift(1) - 1                          # simple monthly returns

    # the strategy itself: the notebook's function, with the app's inputs
    net, gross, w = run_strategy(px_m, rf_m, window=sma_window, lag=lag,
                                 tc=cost_bps / 10_000)
    w_cash = 1 - w.sum(axis=1)                               # the rest is in T-bills
    turnover = w.diff().abs().sum(axis=1)                    # share traded at the start of month t
    ret_ew = rets.mean(axis=1)                               # 20 % in each ETF, no filter
    ret_spy = rets[MARKET]                                   # US equity market

    eff_start = max(pd.Timestamp(start), first_valid_month(px_m, sma_window, lag))
    period = slice(eff_start, pd.Timestamp(end))

    returns = pd.DataFrame({
        STRATEGY_NET: net,
        STRATEGY_GROSS: gross,
        EQUAL_WEIGHT: ret_ew,
        MARKET: ret_spy,
    }).loc[period]
    rf_p = rf_m.loc[period]
    w_p = w.loc[period]
    if returns.empty:
        raise ValueError("No months in the evaluation period.")
    if rf_p.isna().any():
        raise ValueError("T-bill rate missing for some months - check alignment.")
    if w_p.isna().any().any() or rets.loc[period].isna().any().any():
        raise ValueError("Missing prices or signals in the evaluation period.")

    detail = pd.DataFrame({"gross": gross, "net": net, "turnover": turnover,
                           "cash": w_cash}).loc[period]
    return {"returns": returns, "rf": rf_p, "detail": detail, "weights": w_p,
            "eff_start": eff_start}


# --------------------------------------------------------------------------
# Performance measures (notebook sections 11-13)
# --------------------------------------------------------------------------
def cumulative(r: pd.Series | pd.DataFrame) -> pd.Series | pd.DataFrame:
    """Growth of 1, with a starting value of 1 one month before the first return."""
    growth = (1 + r).cumprod()
    start_idx = r.index[0] - pd.DateOffset(months=1)
    if isinstance(r, pd.Series):
        first = pd.Series([1.0], index=[start_idx], name=r.name)
    else:
        first = pd.DataFrame([[1.0] * r.shape[1]], index=[start_idx], columns=r.columns)
    return pd.concat([first, growth])


def drawdown(r: pd.Series | pd.DataFrame) -> pd.Series | pd.DataFrame:
    """Loss since the previous high-water mark, as a positive number."""
    growth = cumulative(r)
    hwm = growth.cummax()
    return (hwm - growth) / hwm


def perf_stats(r: pd.Series, rf: pd.Series, market: pd.Series, bench: pd.Series) -> pd.Series:
    """Performance measures of monthly returns r (all inputs: monthly, same index).

    Beta and alpha are measured against `market` (SPY), tracking error and
    information ratio against `bench` (the equal-weight portfolio).
    """
    k = PERIODS_PER_YEAR
    ex = r - rf                    # excess return of the portfolio
    mex = market - rf              # excess return of the market (SPY)
    beta = ex.cov(mex) / mex.var()
    active = r - bench             # return above the benchmark
    te = active.std()

    value = pd.concat([pd.Series([1.0]), (1 + r).cumprod()], ignore_index=True)   # start at 1
    max_dd = ((value.cummax() - value) / value.cummax()).max()
    cagr = value.iloc[-1] ** (k / len(r)) - 1

    return pd.Series({
        "Average return p.a.":            k * r.mean(),
        "Geometric return p.a. (CAGR)":   cagr,
        "Volatility p.a.":                np.sqrt(k) * r.std(),
        "Sharpe ratio":                   (k * ex.mean()) / (np.sqrt(k) * ex.std()),
        "Beta vs SPY":                    beta,
        "Alpha p.a. vs SPY":              k * (ex.mean() - beta * mex.mean()),
        "Correlation with SPY":           r.corr(market),
        "Tracking error p.a. vs EW":      np.sqrt(k) * te,
        "Information ratio vs EW":        (k * active.mean()) / (np.sqrt(k) * te) if te > 0 else np.nan,
        "Maximum drawdown":               max_dd,
        "Return / max drawdown (Calmar)": cagr / max_dd,
        "Worst month":                    r.min(),
    })


def stats_table(bt: dict) -> pd.DataFrame:
    """Performance measures of all four portfolios (rows = portfolios)."""
    rets, rf = bt["returns"], bt["rf"]
    return pd.DataFrame({name: perf_stats(rets[name], rf, rets[MARKET], rets[EQUAL_WEIGHT])
                         for name in rets.columns}).T
