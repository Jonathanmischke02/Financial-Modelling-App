"""Tests of the calculation module. Offline, on synthetic data.

strategy.py holds the notebook's code (see tests/test_notebook_sync.py); these tests
check that the code behaves as the notebook describes.
"""

import numpy as np
import pandas as pd
import pytest

import strategy as s
from tests.conftest import make_tb3ms

NET, GROSS, EW, SPY = s.STRATEGY_NET, s.STRATEGY_GROSS, s.EQUAL_WEIGHT, s.MARKET


# The notebook's main path -----------------------------------------------------
def notebook_main_path(prices, tb3ms, window=10, lag=1, tc=0.0010,
                       eval_start="2007-01-01", eval_end="2025-12-01"):
    """Sections 5-10 of the notebook as its cells run them one after the other (not
    through run_strategy). The app must give the same monthly returns."""
    rf_annual = tb3ms.reindex(prices.index)
    rets = prices / prices.shift(1) - 1
    rf = rf_annual.shift(1) / 100 / 12
    sma = prices.rolling(window=window).mean()
    signal = (prices > sma).astype(int).where(sma.notna())
    w = 0.20 * signal.shift(lag)
    w_cash = 1 - w.sum(axis=1)
    ret_strategy_gross = (w * rets).sum(axis=1) + w_cash * rf
    turnover = w.diff().abs().sum(axis=1)
    ret_strategy_net = ret_strategy_gross - turnover * tc
    R = pd.DataFrame({NET: ret_strategy_net, GROSS: ret_strategy_gross,
                      EW: rets.mean(axis=1), SPY: rets["SPY"]}).loc[eval_start:eval_end]
    return R, rf.loc[eval_start:eval_end], turnover.loc[eval_start:eval_end]


@pytest.mark.parametrize("window, cost_bps, eval_start", [
    (10, 10, "2007-01-01"),       # the prospectus version
    (6, 25, "2007-01-01"),
    (12, 10, "2007-02-01"),       # a 12-month average has its first weight in Feb 2007
    (10, 0, "2015-06-01"),
])
def test_app_returns_equal_the_notebook_main_path(prices, tb3ms, window, cost_bps, eval_start):
    R, rf_eval, turnover = notebook_main_path(prices, tb3ms, window=window,
                                              tc=cost_bps / 10_000, eval_start=eval_start)
    bt = s.run_backtest(prices, tb3ms, window=window, tc=cost_bps / 10_000, eval_start=eval_start)
    assert bt["R"].index.equals(R.index)                      # same dates as the notebook
    assert list(bt["R"].columns) == list(R.columns)
    np.testing.assert_allclose(bt["R"].values, R.values, rtol=0, atol=1e-15)
    np.testing.assert_allclose(bt["rf_eval"].values, rf_eval.values, rtol=0, atol=1e-18)
    np.testing.assert_allclose(bt["turnover_eval"].values, turnover.values, rtol=0, atol=1e-15)


def test_default_inputs_are_the_notebook_parameters(prices, tb3ms):
    default = s.run_backtest(prices, tb3ms)
    explicit = s.run_backtest(prices, tb3ms, window=10, tc=0.0010, eval_start="2007-01-01", lag=1)
    assert default["R"].equals(explicit["R"])
    r = default["R"]
    assert r.index[0] == pd.Timestamp("2007-01-01") and r.index[-1] == pd.Timestamp("2025-12-01")
    assert len(r) == 228
    assert list(r.columns) == ["Strategy (net)", "Strategy (gross)", "Equal-weight 20%", "SPY"]
    assert not r.isna().any().any()


# Risk-free rate ---------------------------------------------------------------
def test_cash_return_uses_the_previous_month_rate(prices, tb3ms):
    rets, rf = s.returns_and_rf(prices, tb3ms)
    assert rf.index.equals(prices.index) and rets.index.equals(prices.index)
    assert rf.loc["2008-10-01"] == pytest.approx(tb3ms.loc["2008-09-01"] / 100 / 12)
    assert np.isnan(rf.iloc[0])                 # as in the notebook: no rate before Feb 2006
    _, flat = s.returns_and_rf(prices, make_tb3ms(2.4))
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


# Timing -----------------------------------------------------------------------
def _weights(prices, tb3ms, **kwargs):
    _, rf = s.returns_and_rf(prices, tb3ms)
    return s.run_strategy(prices, rf, **kwargs)[2]


def test_no_look_ahead(prices, tb3ms):
    t, t_next = prices.index[100], prices.index[101]
    shocked = prices.copy()
    shocked.loc[t:, "SPY"] *= 0.5            # SPY halves in month t

    w_base, w_shock = _weights(prices, tb3ms), _weights(shocked, tb3ms)
    # the weight held DURING month t was decided at end of t-1 -> unchanged
    assert w_shock.loc[t, "SPY"] == w_base.loc[t, "SPY"]
    assert w_shock.loc[:t].equals(w_base.loc[:t])
    # the crash is only acted upon in t+1
    assert w_shock.loc[t_next, "SPY"] == 0.0


def test_weight_is_previous_month_end_signal(prices, tb3ms):
    bt = s.run_backtest(prices, tb3ms)
    _, signal = s.trend_signal(prices)
    for t in bt["R"].index:
        t_prev = t - pd.DateOffset(months=1)
        assert (bt["w"].loc[t] == s.W_BASE * signal.loc[t_prev]).all()


def test_signal_is_nan_during_warm_up(prices):
    sma, sig = s.trend_signal(prices, 10)
    assert sig.iloc[:9].isna().all().all() and sma.iloc[:9].isna().all().all()
    assert sig.iloc[9:].notna().all().all()
    assert set(np.unique(sig.iloc[9:].values)) <= {0.0, 1.0}


def test_longer_window_moves_the_start_later(prices, tb3ms):
    bt12 = s.run_backtest(prices, tb3ms, window=12)
    assert bt12["eval_start"] == pd.Timestamp("2007-02-01")
    assert bt12["R"].index[0] == bt12["eval_start"]
    # the notebook's safety check: a 12-month average has no weight in January 2007
    _, rf = s.returns_and_rf(prices, tb3ms)
    with pytest.raises(AssertionError, match="no signal yet in Jan 2007"):
        s.run_strategy(prices, rf, window=12, eval_start=s.EVAL_START)


# Weights, cash and costs ------------------------------------------------------
def test_weights_and_cash_are_valid(prices, tb3ms):
    bt = s.run_backtest(prices, tb3ms)
    w, cash = bt["w"], bt["w_cash"]
    assert np.isin(w.values.round(12), [0.0, 0.2]).all()
    assert ((cash > -1e-12) & (cash < 1 + 1e-12)).all()
    assert np.allclose(w.sum(axis=1) + cash, 1.0)


def test_all_cash_portfolio_earns_rf(prices, tb3ms):
    falling = prices.copy()
    falling[:] = np.linspace(200, 50, len(prices))[:, None]     # always below the average
    bt = s.run_backtest(falling, tb3ms)
    assert (bt["w"] == 0).all().all()
    assert np.allclose(bt["R"][NET], bt["rf_eval"])
    assert (bt["turnover_eval"] == 0).all()


def test_always_invested_strategy_equals_equal_weight(prices, tb3ms):
    rising = prices.copy()
    rising[:] = np.linspace(50, 200, len(prices))[:, None] * (1 + np.arange(5) / 10)
    bt = s.run_backtest(rising, tb3ms)
    assert np.allclose(bt["R"][NET], bt["R"][EW])


def test_costs_are_charged_on_signal_switches_only(prices, tb3ms):
    bt = s.run_backtest(prices, tb3ms, tc=0.0010)
    free = s.run_backtest(prices, tb3ms, tc=0.0)
    net, gross, turnover = bt["R"][NET], bt["R"][GROSS], bt["turnover_eval"]

    assert np.allclose(gross - net, turnover * 0.0010)
    assert (1 + net).prod() < (1 + gross).prod()
    assert np.allclose(free["R"][NET], gross)
    # turnover is a whole number of 20 % switches (no drift trades are charged)
    assert np.allclose(turnover / 0.2, (turnover / 0.2).round())
    # the benchmarks carry no costs
    assert bt["R"][EW].equals(free["R"][EW])
    assert bt["R"][SPY].equals(free["R"][SPY])


def test_initial_purchase_is_not_charged(prices, tb3ms):
    bt = s.run_backtest(prices, tb3ms)
    w_all = _weights(prices, tb3ms)
    first = bt["R"].index[0]
    before = first - pd.DateOffset(months=1)
    expected = (w_all.loc[first] - w_all.loc[before]).abs().sum()
    assert bt["turnover_eval"].iloc[0] == pytest.approx(expected)


# Performance measures ---------------------------------------------------------
def test_alpha_beta_on_constructed_series(prices, tb3ms):
    rets, rf = s.returns_and_rf(prices, tb3ms)
    market, rf_m = rets["SPY"].iloc[1:], rf.iloc[1:]
    r = rf_m + 0.002 + 0.5 * (market - rf_m)
    stats = s.perf_stats(r, rf_m, market, market)
    assert stats["Beta vs SPY"] == pytest.approx(0.5)
    assert stats["Alpha p.a. vs SPY"] == pytest.approx(0.024)     # 0.002 x 12, beta not annualised
    assert stats["Average return p.a."] == pytest.approx(r.mean() * 12)
    assert stats["Volatility p.a."] == pytest.approx(r.std() * np.sqrt(12))
    ex = r - rf_m
    assert stats["Sharpe ratio"] == pytest.approx(ex.mean() * 12 / (ex.std() * np.sqrt(12)))


def test_performance_table_has_the_notebook_layout(prices, tb3ms):
    bt = s.run_backtest(prices, tb3ms)
    stats = s.performance_table(bt["R"], bt["rf_eval"])
    assert stats.shape == (12, 4)                     # measures in rows, portfolios in columns
    assert list(stats.columns) == [NET, GROSS, EW, SPY]
    assert stats.loc["Beta vs SPY", SPY] == pytest.approx(1.0)
    assert stats.loc["Alpha p.a. vs SPY", SPY] == pytest.approx(0.0, abs=1e-12)
    assert np.isnan(stats.loc["Information ratio vs EW", EW])
    assert stats.drop(index="Information ratio vs EW").notna().all().all()
    assert (stats.loc["Maximum drawdown"] >= 0).all()


def test_cumulative_performance_starts_at_one_a_month_early(prices, tb3ms):
    bt = s.run_backtest(prices, tb3ms)
    growth = s.cumulative_performance(bt["R"])
    assert growth.index[0] == pd.Timestamp("2006-12-01")       # = end of December 2006
    assert (growth.iloc[0] == 1.0).all()
    assert len(growth) == len(bt["R"]) + 1
    assert growth.index.is_monotonic_increasing
    assert growth["SPY"].iloc[-1] == pytest.approx((1 + bt["R"]["SPY"]).prod())


def test_drawdown_simple_case():
    idx = pd.date_range("2020-01-01", periods=3, freq="MS")
    r = pd.DataFrame({"x": [0.10, -0.50, 0.20]}, index=idx)
    dd = s.drawdowns(s.cumulative_performance(r))["x"]
    assert dd.max() == pytest.approx(0.50)       # a loss is a positive number
    assert dd.iloc[0] == 0.0
    x = r["x"]
    assert s.perf_stats(x, x * 0, x, x * 0.5)["Maximum drawdown"] == pytest.approx(0.50)


# Data loading -----------------------------------------------------------------
def _fake_yf(monkeypatch, frame, calls=None):
    import sys
    import types

    def download(*args, **kwargs):
        if calls is not None:
            calls.append((args, kwargs))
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
    args, kwargs = calls[0]
    assert args == (s.TICKERS,)
    assert kwargs == {"start": "2006-02-01", "end": "2026-01-01", "interval": "1mo",
                      "auto_adjust": True, "progress": False}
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
    with pytest.raises(AssertionError, match="Unexpected missing prices"):
        s.load_prices()
