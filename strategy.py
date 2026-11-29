"""
Calculations of the Trend-Following Tactical Asset Allocation strategy
(2270 Financial Modeling, Nova SBE - group assignment, Moodle group AE).

RULE OF THIS FILE: the app does not have its own version of any calculation.
Every calculation below is the code of the group's backtest notebook, copied
unchanged, with the notebook's own names (prices, rets, rf, sma, signal, w,
R, growth, hwm, dd, ...). The notebook section is named above each block.

- `run_strategy` and `perf_stats` are the notebook's two functions, character
  for character.
- The other notebook cells are plain code, not functions. Here each of them is
  wrapped in a small function so that the app can call it; the lines inside
  are the notebook's lines.
- `run_backtest` is the only app-specific function. It contains no formula:
  it calls the functions above for the inputs chosen in the app and cuts the
  results to the evaluation period.

tests/test_notebook_sync.py compares this file with the notebook and fails if
the two differ. If the notebook changes, change this file in the same way.

Dates: as in the notebook, every month is labelled by its FIRST day. The row
2008-10-01 holds the price at the end of October 2008 and the return of
October 2008.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Notebook section 1: parameters (all assumptions of the backtest)
# --------------------------------------------------------------------------
# --- asset universe: ticker -> asset class ---------------------------------
ASSETS = {
    'SPY': 'US equities',
    'EFA': 'Developed ex-US equities',
    'IEF': 'US Treasuries 7-10y',
    'VNQ': 'US real estate (REITs)',
    'DBC': 'Commodities',
}
TICKERS = list(ASSETS.keys())          # ['SPY', 'EFA', 'IEF', 'VNQ', 'DBC']

# --- sample period (set explicitly, as required) -----------------------------
DATA_START = '2006-02-01'   # first month with data for all five ETFs
DATA_END   = '2026-01-01'   # exclusive in yfinance -> last month = Dec 2025
EVAL_START = '2007-01-01'   # first month of the evaluation
EVAL_END   = '2025-12-01'   # last month of the evaluation

# --- strategy rule -------------------------------------------------------------
SMA_WINDOW = 10             # moving-average window in months
W_BASE     = 0.20           # weight of each asset when its trend is positive
LAG        = 1              # signal of month t is traded for month t+1

# --- implementation --------------------------------------------------------------
TC = 0.0010                 # 0.10% cost per unit of turnover

# --- FRED API (risk-free rate / cash) ----------------------------------------------
RF_SERIES    = 'TB3MS'                               # 3-month T-bill rate, monthly
# The notebook sets FRED_API_KEY here. This repository is public, so the app reads the
# same key from Streamlit's secrets or from the environment variable of that name.
FRED_KEY_NAME = 'FRED_API_KEY'

# portfolio names (the column names of R in the notebook)
STRATEGY_NET, STRATEGY_GROSS = 'Strategy (net)', 'Strategy (gross)'
EQUAL_WEIGHT, MARKET = 'Equal-weight 20%', 'SPY'


# --------------------------------------------------------------------------
# Notebook section 2: prices from the Yahoo Finance API
# --------------------------------------------------------------------------
def load_prices() -> pd.DataFrame:
    """Monthly adjusted close prices of the five ETFs (notebook sections 2 and 4)."""
    import yfinance as yf

    raw = yf.download(TICKERS, start=DATA_START, end=DATA_END,
                      interval='1mo', auto_adjust=True, progress=False)
    if raw is None or raw.empty:                       # app only: a readable error message
        raise RuntimeError('No price data returned by Yahoo Finance '
                           '(rate limit or network problem). Try again later.')

    prices = raw['Close'][TICKERS].copy()      # adjusted close, columns in our order

    # drop time-zone information if Yahoo sends any ...
    if prices.index.tz is not None:
        prices.index = prices.index.tz_localize(None)
    # ... and label every month by its first day, so that the index matches FRED exactly
    prices.index = prices.index.to_period('M').to_timestamp()
    prices.index.name = 'Date'

    # the notebook's checks (sections 4 and 5)
    missing_after_feb06 = prices.loc['2006-03-01':].isna().sum().sum()
    assert missing_after_feb06 == 0, f'Unexpected missing prices after Feb 2006: {missing_after_feb06}'
    assert prices.index.is_unique, 'Duplicate months in the price data'
    return prices


# --------------------------------------------------------------------------
# Notebook section 3: the risk-free rate from the FRED API
# --------------------------------------------------------------------------
def load_tb3ms(api_key: str | None = None) -> pd.Series:
    """TB3MS, the 3-month T-bill rate in % p.a. (notebook section 3)."""
    FRED_API_KEY = api_key or os.environ.get(FRED_KEY_NAME)
    if not FRED_API_KEY:                               # app only: a readable error message
        raise RuntimeError(f'No FRED API key found. Set {FRED_KEY_NAME} in '
                           '.streamlit/secrets.toml (local) or in the Secrets '
                           'settings of the app (Streamlit Cloud).')
    from fredapi import Fred

    fred = Fred(api_key=FRED_API_KEY)
    tb3ms = fred.get_series(RF_SERIES, observation_start='2006-01-01', observation_end=EVAL_END)

    tb3ms.index = tb3ms.index.to_period('M').to_timestamp()   # same monthly labels as prices
    tb3ms.name = 'TB3MS'
    return tb3ms


# --------------------------------------------------------------------------
# Notebook sections 5 and 6: alignment, monthly returns and the cash return
# --------------------------------------------------------------------------
def returns_and_rf(prices: pd.DataFrame, tb3ms: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    """Simple monthly returns of each ETF and the monthly cash return."""
    rf_annual = tb3ms.reindex(prices.index)          # same months as prices, in % p.a.

    rets = prices / prices.shift(1) - 1        # simple monthly returns of each ETF
    rf = rf_annual.shift(1) / 100 / 12         # monthly cash return (rate known at the start of the month)
    rf.name = 'rf'
    return rets, rf


# --------------------------------------------------------------------------
# Notebook section 7: the trend signal
# --------------------------------------------------------------------------
def trend_signal(prices: pd.DataFrame, SMA_WINDOW: int = SMA_WINDOW) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The moving average and the signal (1 = above trend, 0 = below, NaN = not enough data yet)."""
    sma = prices.rolling(window=SMA_WINDOW).mean()            # 10-month simple moving average
    signal = (prices > sma).astype(int).where(sma.notna())    # 1 = above trend, 0 = below, NaN = not enough data yet
    return sma, signal


# --------------------------------------------------------------------------
# Notebook section 15: run_strategy = sections 6-10 in one function.
# Copied from the notebook character for character.
# --------------------------------------------------------------------------
def run_strategy(prices, rf, window=SMA_WINDOW, lag=LAG, tc=TC, w_base=None, eval_start=None):
    """Sections 6-10 in one function. Returns monthly net returns, gross returns and weights.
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


# --------------------------------------------------------------------------
# Notebook section 11: cumulative performance (all series start at 1)
# --------------------------------------------------------------------------
def cumulative_performance(R):
    """Value of 1 invested one month before the first return."""
    growth = (1 + R).cumprod()
    growth.loc[R.index[0] - pd.DateOffset(months=1)] = 1.0   # start value 1 at the end of the month before
    growth = growth.sort_index()
    return growth


# --------------------------------------------------------------------------
# Notebook section 12: drawdowns
# --------------------------------------------------------------------------
def drawdowns(growth):
    """Loss since the previous high-water mark (positive number = loss since the peak)."""
    hwm = growth.cummax()               # high-water mark
    dd = (hwm - growth) / hwm           # drawdown (positive number = loss since the peak)
    return dd


# --------------------------------------------------------------------------
# Notebook section 13: performance measures.
# Copied from the notebook character for character.
# --------------------------------------------------------------------------
def perf_stats(r, rf, market, bench):
    """Performance measures of monthly returns r (all inputs: monthly pandas Series, same index)."""
    ex  = r - rf                   # excess return of the portfolio
    mex = market - rf              # excess return of the market (SPY)
    beta = ex.cov(mex) / mex.var()
    active = r - bench             # return above the benchmark (tracking difference)
    te = active.std()

    value = pd.concat([pd.Series([1.0]), (1 + r).cumprod()], ignore_index=True)   # start at 1
    max_dd = ((value.cummax() - value) / value.cummax()).max()

    return pd.Series({
        'Average return p.a.':          12 * r.mean(),
        'Geometric return p.a. (CAGR)': value.iloc[-1] ** (12 / len(r)) - 1,
        'Volatility p.a.':              np.sqrt(12) * r.std(),
        'Sharpe ratio':                 (12 * ex.mean()) / (np.sqrt(12) * ex.std()),
        'Beta vs SPY':                  beta,
        'Alpha p.a. vs SPY':            12 * (ex.mean() - beta * mex.mean()),
        'Correlation with SPY':         r.corr(market),
        'Tracking error p.a. vs EW':    np.sqrt(12) * te,
        'Information ratio vs EW':      (12 * active.mean()) / (np.sqrt(12) * te) if te > 0 else np.nan,
        'Maximum drawdown':             max_dd,
        'Return / max drawdown (Calmar)': (value.iloc[-1] ** (12 / len(r)) - 1) / max_dd,
        'Worst month':                  r.min(),
    })


def performance_table(R, rf_eval):
    """Table 1 of the notebook: rows = measures, columns = portfolios."""
    stats = pd.DataFrame({col: perf_stats(R[col], rf_eval, R['SPY'], R['Equal-weight 20%'])
                          for col in R.columns})
    return stats


# --------------------------------------------------------------------------
# Notebook section 16: calendar-year returns
# --------------------------------------------------------------------------
def calendar_year_returns(R):
    """Return of each calendar year for every portfolio."""
    calendar = (1 + R).groupby(R.index.year).prod() - 1
    calendar.index.name = 'Year'
    return calendar


# --------------------------------------------------------------------------
# App only: run the notebook's steps for the inputs chosen in the app.
# No formula in here - only calls of the functions above and the cut to the
# evaluation period.
# --------------------------------------------------------------------------
def run_backtest(prices: pd.DataFrame, tb3ms: pd.Series, window: int = SMA_WINDOW,
                 tc: float = TC, eval_start=EVAL_START, lag: int = LAG) -> dict:
    """Strategy and benchmarks from `eval_start` to EVAL_END.

    If the moving average has no signal yet in `eval_start` (a 12-month average
    in January 2007), the evaluation starts in the first month in which every
    ETF has a weight, as in the notebook's window comparison (section 15).
    """
    rets, rf = returns_and_rf(prices, tb3ms)
    _, _, w = run_strategy(prices, rf, window=window, lag=lag, tc=tc)
    eval_start = max(pd.Timestamp(eval_start), w.dropna().index[0])

    # the notebook's function, with its safety check against silent cash
    ret_strategy_net, ret_strategy_gross, w = run_strategy(prices, rf, window=window, lag=lag,
                                                           tc=tc, eval_start=eval_start)
    w_cash = 1 - w.sum(axis=1)              # the rest is in T-bills
    turnover = w.diff().abs().sum(axis=1)          # share of the portfolio traded at the start of month t
    ret_ew  = rets.mean(axis=1)                                 # 20% in each ETF, no filter
    ret_spy = rets['SPY']                                       # US equity market

    # collect everything for the evaluation period in one table (notebook section 10)
    R = pd.DataFrame({
        'Strategy (net)':   ret_strategy_net,
        'Strategy (gross)': ret_strategy_gross,
        'Equal-weight 20%': ret_ew,
        'SPY':              ret_spy,
    }).loc[eval_start:EVAL_END]
    rf_eval = rf.loc[eval_start:EVAL_END]
    turnover_eval = turnover.loc[eval_start:EVAL_END]
    assert R.notna().all().all() and rf_eval.notna().all(), 'Missing returns in the evaluation period'

    return {'R': R, 'rf_eval': rf_eval, 'turnover_eval': turnover_eval,
            'w': w.loc[eval_start:EVAL_END], 'w_cash': w_cash.loc[eval_start:EVAL_END],
            'eval_start': eval_start}
