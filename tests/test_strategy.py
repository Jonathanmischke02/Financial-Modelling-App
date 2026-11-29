"""Tests of the calculation module. Offline, on synthetic data."""

import numpy as np
import pandas as pd
import pytest

import strategy as s
from tests.conftest import make_tb3ms

NET, GROSS, EW, SPY = s.STRATEGY_NET, s.STRATEGY_GROSS, s.EQUAL_WEIGHT, s.MARKET


# Notebook reference ---------------------------------------------------------
def notebook_reference(prices_ms: pd.DataFrame, tb3ms: pd.Series, window=10, lag=1, tc=0.0010,
                       eval_start="2007-01-01", eval_end="2025-12-01"):
    """The steps of the group's notebook (sections 5-13), written out as in the notebook,
    on the notebook's own month-start index. Independent of strategy.py."""
    rf_annual = tb3ms.reindex(prices_ms.index)
    rets = prices_ms / prices_ms.shift(1) - 1
    rf = rf_annual.shift(1) / 100 / 12
    sma = prices_ms.rolling(window=window).mean()
    signal = (prices_ms > sma).astype(int).where(sma.notna())
    w = 0.20 * signal.shift(lag)
    w_cash = 1 - w.sum(axis=1)
    gross = (w * rets).sum(axis=1) + w_cash * rf
    turnover = w.diff().abs().sum(axis=1)
    net = gross - turnover * tc
    R = pd.DataFrame({NET: net, GROSS: gross, EW: rets.mean(axis=1),
                      SPY: rets["SPY"]}).loc[eval_start:eval_end]
    rf_eval = rf.loc[eval_start:eval_end]

    def perf(r, rf, market, bench):
        ex, mex = r - rf, market - rf
        beta = ex.cov(mex) / mex.var()
        active = r - bench
        te = active.std()
        value = pd.concat([pd.Series([1.0]), (1 + r).cumprod()], ignore_index=True)
        max_dd = ((value.cummax() - value) / value.cummax()).max()
        return pd.Series({
            "Average return p.a.": 12 * r.mean(),
            "Geometric return p.a. (CAGR)": value.iloc[-1] ** (12 / len(r)) - 1,
            "Volatility p.a.": np.sqrt(12) * r.std(),
            "Sharpe ratio": (12 * ex.mean()) / (np.sqrt(12) * ex.std()),
            "Beta vs SPY": beta,
            "Alpha p.a. vs SPY": 12 * (ex.mean() - beta * mex.mean()),
            "Correlation with SPY": r.corr(market),
            "Tracking error p.a. vs EW": np.sqrt(12) * te,
            "Information ratio vs EW": (12 * active.mean()) / (np.sqrt(12) * te) if te > 0 else np.nan,
            "Maximum drawdown": max_dd,
            "Return / max drawdown (Calmar)": (value.iloc[-1] ** (12 / len(r)) - 1) / max_dd,
            "Worst month": r.min(),
        })

    stats = pd.DataFrame({c: perf(R[c], rf_eval, R[SPY], R[EW]) for c in R.columns})
    return R, rf_eval, turnover.loc[eval_start:eval_end], stats


@pytest.mark.parametrize("window, cost_bps, eval_start", [
    (10, 10.0, "2007-01-01"),     # the prospectus version
    (6, 25.0, "2007-01-01"),
    (12, 10.0, "2007-02-01"),     # a 12-month average has its first weight in Feb 2007
    (10, 0.0, "2015-06-01"),
])
def test_matches_the_notebook(prices, tb3ms, rf, window, cost_bps, eval_start):
    R, rf_eval, turnover, stats = notebook_reference(
        prices, tb3ms, window=window, tc=cost_bps / 10_000, eval_start=eval_start)
    bt = s.run_backtest(prices, tb3ms, sma_window=window, cost_bps=cost_bps, start=eval_start)

    assert bt["returns"].index.equals(R.index)          # same dates as the notebook
    assert list(bt["returns"].columns) == list(R.columns)
    np.testing.assert_allclose(bt["returns"].values, R.values, rtol=0, atol=1e-15)
    np.testing.assert_allclose(bt["rf"].values, rf_eval.values, rtol=0, atol=1e-18)
    np.testing.assert_allclose(bt["detail"]["turnover"].values, turnover.values, rtol=0, atol=1e-15)

    table = s.stats_table(bt)
    assert list(table.columns) == list(stats.index)
    np.testing.assert_allclose(table.T.values.astype(float), stats.values.astype(float),
                               rtol=1e-12, atol=1e-14, equal_nan=True)


# Risk-free rate -------------------------------------------------------------
def test_rf_conversion_alignment_and_one_month_lag(prices, tb3ms):
    rf = s.monthly_rf(tb3ms, prices.index)
    assert rf.index.equals(prices.index)
    # the return of month t uses the rate of month t-1
    assert rf.loc["2008-10-01"] == pytest.approx(tb3ms.loc["2008-09-01"] / 100 / 12)
    assert np.isnan(rf.iloc[0])                 # as in the notebook: no rate before Feb 2006

    flat = s.monthly_rf(make_tb3ms(2.4), prices.index)
    assert np.allclose(flat.iloc[1:].values, 0.024 / 12)


def test_load_tb3ms_needs_a_key_and_uses_the_fred_api(monkeypatch):
    import sys
    import types

    monkeypatch.delenv(s.FRED_KEY_NAME, raising=False)
    with pytest.raises(RuntimeError, match="FRED API key"):
        s.load_tb3ms()

    calls = {}

    class FakeFred:
        def __init__(self, api_key):
            calls["key"] = api_key

        def get_series(self, series, observation_start, observation_end):
            calls["args"] = (series, observation_start, observation_end)
            return make_tb3ms()

    monkeypatch.setitem(sys.modules, "fredapi", types.SimpleNamespace(Fred=FakeFred))
    monkeypatch.setenv(s.FRED_KEY_NAME, "from-env")
    tb = s.load_tb3ms()
    assert calls == {"key": "from-env", "args": ("TB3MS", "2006-01-01", "2025-12-01")}
    assert tb.index[0] == pd.Timestamp("2006-01-01") and tb.index[-1] == pd.Timestamp("2025-12-01")
    s.load_tb3ms("explicit")
    assert calls["key"] == "explicit"


# Timing ---------------------------------------------------------------------
def test_no_look_ahead(prices):
    t = prices.index[100]
    t_next = prices.index[101]
    shocked = prices.copy()
    shocked.loc[t:, "SPY"] *= 0.5            # SPY halves in month t

    w_base = s.strategy_weights(prices)
    w_shock = s.strategy_weights(shocked)

    # the weight held DURING month t was decided at end of t-1 -> unchanged
    assert w_shock.loc[t, "SPY"] == w_base.loc[t, "SPY"]
    assert w_shock.loc[:t].equals(w_base.loc[:t])
    # the crash is only acted upon in t+1
    assert w_shock.loc[t_next, "SPY"] == 0.0


def test_weight_is_previous_month_end_signal(prices, rf):
    bt = s.run_backtest(prices, rf)
    signal = s.trend_signal(prices)
    for t in bt["returns"].index:
        t_prev = t - pd.DateOffset(months=1)
        assert (bt["weights"].loc[t] == s.WEIGHT_PER_ASSET * signal.loc[t_prev]).all()


def test_signal_is_nan_during_warm_up(prices):
    sig = s.trend_signal(prices, 10)
    assert sig.iloc[:9].isna().all().all()
    assert sig.iloc[9:].notna().all().all()
    assert set(np.unique(sig.iloc[9:].values)) <= {0.0, 1.0}


# Weights, cash and costs ----------------------------------------------------
def test_weights_and_cash_are_valid(prices, rf):
    bt = s.run_backtest(prices, rf)
    w, cash = bt["weights"], bt["detail"]["cash"]
    assert np.isin(w.values.round(12), [0.0, 0.2]).all()
    assert ((cash > -1e-12) & (cash < 1 + 1e-12)).all()
    assert np.allclose(w.sum(axis=1) + cash, 1.0)


def test_all_cash_portfolio_earns_rf(prices, rf):
    falling = prices.copy()
    falling[:] = np.linspace(200, 50, len(prices))[:, None]     # always below the average
    bt = s.run_backtest(falling, rf)
    assert (bt["weights"] == 0).all().all()
    assert np.allclose(bt["returns"][NET], bt["rf"])
    assert np.allclose(bt["rf"], s.monthly_rf(rf, falling.index).loc[bt["rf"].index])
    assert (bt["detail"]["turnover"] == 0).all()


def test_always_invested_strategy_equals_equal_weight(prices, rf):
    rising = prices.copy()
    rising[:] = np.linspace(50, 200, len(prices))[:, None] * (1 + np.arange(5) / 10)
    bt = s.run_backtest(rising, rf)
    assert np.allclose(bt["returns"][NET], bt["returns"][EW])


def test_costs_are_charged_on_signal_switches_only(prices, rf):
    bt = s.run_backtest(prices, rf, cost_bps=10)
    free = s.run_backtest(prices, rf, cost_bps=0)
    net, gross = bt["returns"][NET], bt["returns"][GROSS]
    turnover = bt["detail"]["turnover"]

    assert np.allclose(gross - net, turnover * 0.0010)
    assert (1 + net).prod() < (1 + gross).prod()
    assert np.allclose(free["returns"][NET], gross)
    # turnover is a whole number of 20 % switches (no drift trades are charged)
    assert np.allclose(turnover / 0.2, (turnover / 0.2).round())
    # the benchmarks carry no costs
    assert bt["returns"][EW].equals(free["returns"][EW])
    assert bt["returns"][SPY].equals(free["returns"][SPY])


def test_initial_purchase_is_not_charged(prices, rf):
    bt = s.run_backtest(prices, rf)
    w_all = s.strategy_weights(prices)
    first = bt["returns"].index[0]
    before = first - pd.DateOffset(months=1)
    expected = (w_all.loc[first] - w_all.loc[before]).abs().sum()
    assert bt["detail"]["turnover"].iloc[0] == pytest.approx(expected)


# Period ---------------------------------------------------------------------
def test_default_run_period_and_no_nans(prices, rf):
    bt = s.run_backtest(prices, rf)
    r = bt["returns"]
    assert r.index[0] == pd.Timestamp("2007-01-01")
    assert r.index[-1] == pd.Timestamp("2025-12-01")
    assert len(r) == 228
    assert bt["eff_start"] == pd.Timestamp("2007-01-01")
    assert not r.isna().any().any()
    assert not bt["detail"].isna().any().any()
    assert list(r.columns) == ["Strategy (net)", "Strategy (gross)", "Equal-weight 20%", "SPY"]


def test_longer_sma_moves_start_later(prices, rf):
    bt10 = s.run_backtest(prices, rf, sma_window=10)
    bt12 = s.run_backtest(prices, rf, sma_window=12)
    assert bt12["eff_start"] == pd.Timestamp("2007-02-01")
    assert bt12["eff_start"] > bt10["eff_start"]
    assert bt12["returns"].index[0] == bt12["eff_start"]


# Performance measures -------------------------------------------------------
def test_alpha_beta_on_constructed_series(prices, rf):
    market = prices["SPY"].pct_change().dropna()
    rf_m = s.monthly_rf(rf, prices.index).reindex(market.index).fillna(0.002)
    r = rf_m + 0.002 + 0.5 * (market - rf_m)
    stats = s.perf_stats(r, rf_m, market, market)
    assert stats["Beta vs SPY"] == pytest.approx(0.5)
    assert stats["Alpha p.a. vs SPY"] == pytest.approx(0.024)     # 0.002 x 12, beta not annualised
    assert stats["Average return p.a."] == pytest.approx(r.mean() * 12)
    assert stats["Volatility p.a."] == pytest.approx(r.std() * np.sqrt(12))
    ex = r - rf_m
    assert stats["Sharpe ratio"] == pytest.approx(ex.mean() * 12 / (ex.std() * np.sqrt(12)))


def test_stats_table_shape_and_benchmark_rows(prices, rf):
    table = s.stats_table(s.run_backtest(prices, rf))
    assert table.shape == (4, 12)
    assert list(table.index) == [NET, GROSS, EW, SPY]
    assert table.loc[SPY, "Beta vs SPY"] == pytest.approx(1.0)
    assert table.loc[SPY, "Alpha p.a. vs SPY"] == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(table.loc[EW, "Information ratio vs EW"])
    assert table.drop(columns="Information ratio vs EW").notna().all().all()
    assert (table["Maximum drawdown"] >= 0).all()


def test_cumulative_starts_at_one_a_month_early(prices, rf):
    bt = s.run_backtest(prices, rf)
    cum = s.cumulative(bt["returns"])
    assert cum.index[0] == pd.Timestamp("2006-12-01")       # = end of December 2006
    assert (cum.iloc[0] == 1.0).all()
    assert len(cum) == len(bt["returns"]) + 1
    assert cum["SPY"].iloc[-1] == pytest.approx((1 + bt["returns"]["SPY"]).prod())


def test_drawdown_simple_case():
    idx = pd.date_range("2020-01-01", periods=3, freq="MS")
    r = pd.Series([0.10, -0.50, 0.20], index=idx)
    dd = s.drawdown(r)
    assert dd.max() == pytest.approx(0.50)       # a loss is a positive number
    assert dd.iloc[0] == 0.0
    assert s.perf_stats(r, r * 0, r, r * 0.5)["Maximum drawdown"] == pytest.approx(0.50)


# Data loading ---------------------------------------------------------------
def _fake_yf(monkeypatch, frame, calls=None):
    import sys
    import types

    def download(*args, **kwargs):
        if calls is not None:
            calls.append(kwargs)
        return frame

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=download))


def _monthly_frame(drop=None):
    idx = pd.date_range("2006-02-01", "2025-12-01", freq="MS")     # Yahoo: first day of the month
    close = pd.DataFrame(100.0, index=idx, columns=s.TICKERS)
    if drop:
        close[drop] = np.nan
    return pd.concat({"Close": close}, axis=1)


def test_load_prices_uses_the_notebook_download_and_labels(monkeypatch):
    calls = []
    _fake_yf(monkeypatch, _monthly_frame(), calls)
    px = s.load_prices()
    assert calls[0]["interval"] == "1mo" and calls[0]["auto_adjust"] is True
    assert (calls[0]["start"], calls[0]["end"]) == ("2006-02-01", "2026-01-01")
    assert list(px.columns) == s.TICKERS
    assert px.shape == (239, 5)
    assert px.index[0] == pd.Timestamp("2006-02-01")
    assert px.index[-1] == pd.Timestamp(s.EVAL_END)
    assert px.index.is_month_start.all()


def test_load_prices_rejects_empty_and_incomplete_downloads(monkeypatch):
    _fake_yf(monkeypatch, pd.DataFrame())
    with pytest.raises(RuntimeError, match="No price data"):
        s.load_prices()
    _fake_yf(monkeypatch, _monthly_frame(drop="IEF"))
    with pytest.raises(RuntimeError, match="IEF"):
        s.load_prices()


# The notebook's function ------------------------------------------------------
def test_run_strategy_is_the_notebooks_function_and_drives_the_app(prices, tb3ms):
    rf_m = s.monthly_rf(tb3ms, prices.index)
    net, gross, w = s.run_strategy(prices, rf_m, eval_start=s.EVAL_START)
    bt = s.run_backtest(prices, tb3ms)
    idx = bt["returns"].index
    assert bt["returns"][NET].equals(net.loc[idx])
    assert bt["returns"][GROSS].equals(gross.loc[idx])
    assert bt["weights"].equals(w.loc[idx])
    # the notebook's safety check: a 12-month average has no weight in January 2007
    with pytest.raises(AssertionError, match="no signal yet in Jan 2007"):
        s.run_strategy(prices, rf_m, window=12, eval_start=s.EVAL_START)
