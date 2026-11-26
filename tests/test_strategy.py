"""Tests of the calculation module. Offline, on synthetic data."""

import numpy as np
import pandas as pd
import pytest

import strategy as s


# 1 ------------------------------------------------------------------------
def test_rf_conversion_and_alignment(prices, tb3ms):
    rf = s.tb3ms_to_monthly(tb3ms)
    assert np.allclose(rf.values, 0.024 / 12)
    # FRED dates on the 1st, prices on the month end -> must line up after conversion
    assert rf.loc[prices.index[0]:].index.equals(prices.index)


# 2 ------------------------------------------------------------------------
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


# 3 ------------------------------------------------------------------------
def test_weights_and_cash_are_valid(prices, rf):
    bt = s.run_backtest(prices, rf)
    w, cash = bt["weights"], bt["detail"]["cash"]
    assert np.isin(w.values.round(12), [0.0, 0.2]).all()
    assert ((cash > -1e-12) & (cash < 1 + 1e-12)).all()
    assert np.allclose(w.sum(axis=1) + cash, 1.0)


# 4 ------------------------------------------------------------------------
def test_all_cash_portfolio_earns_rf(prices, rf):
    rets = prices.pct_change().dropna()
    w = pd.DataFrame(0.0, index=rets.index, columns=rets.columns)
    out = s.portfolio_returns(w, rets, rf, cost_bps=10)
    assert np.allclose(out["gross"], rf.reindex(rets.index))
    assert np.allclose(out["net"], rf.reindex(rets.index))
    assert (out["turnover"] == 0).all()


# 5 ------------------------------------------------------------------------
def test_costs_reduce_returns(prices, rf):
    bt = s.run_backtest(prices, rf, cost_bps=10)
    net, gross = bt["returns"]["Trend strategy"], bt["returns"]["Trend strategy (gross)"]
    assert (net <= gross + 1e-15).all()
    assert (1 + net).prod() < (1 + gross).prod()

    free = s.run_backtest(prices, rf, cost_bps=0)
    assert np.allclose(free["returns"]["Trend strategy"], gross)
    # the equal-weight benchmark pays costs too, SPY does not
    assert (1 + bt["returns"]["Equal weight 5 assets"]).prod() < \
           (1 + free["returns"]["Equal weight 5 assets"]).prod()
    assert bt["returns"]["SPY"].equals(free["returns"]["SPY"])


def test_first_month_counts_initial_purchase(prices, rf):
    bt = s.run_backtest(prices, rf)
    assert bt["detail"]["turnover"].iloc[0] == pytest.approx(bt["weights"].iloc[0].sum())


# 6 ------------------------------------------------------------------------
def test_default_run_period_and_no_nans(prices, rf):
    bt = s.run_backtest(prices, rf)
    r = bt["returns"]
    assert r.index[0] == pd.Timestamp("2007-01-31")
    assert r.index[-1] == pd.Timestamp("2026-10-31")
    assert bt["eff_start"] == pd.Timestamp("2007-01-31")
    assert not r.isna().any().any()
    assert not bt["detail"].isna().any().any()
    assert list(r.columns) == ["Trend strategy", "Trend strategy (gross)",
                               "Equal weight 5 assets", "SPY"]


# 7 ------------------------------------------------------------------------
def test_longer_sma_moves_start_later(prices, rf):
    bt10 = s.run_backtest(prices, rf, sma_window=10)
    bt12 = s.run_backtest(prices, rf, sma_window=12)
    assert bt12["eff_start"] > bt10["eff_start"]
    assert bt12["returns"].index[0] == bt12["eff_start"]


def test_signal_is_nan_during_warm_up(prices):
    sig = s.trend_signal(prices, 10)
    assert sig.iloc[:9].isna().all().all()
    assert sig.iloc[9:].notna().all().all()
    assert set(np.unique(sig.iloc[9:].values)) <= {0.0, 1.0}


# 8 ------------------------------------------------------------------------
def test_alpha_beta_on_constructed_series(prices, rf):
    bench = prices["SPY"].pct_change().dropna()
    rf_m = rf.reindex(bench.index)
    r = rf_m + 0.002 + 0.5 * (bench - rf_m)
    stats = s.perf_stats(r, bench, rf_m)
    assert stats["Beta"] == pytest.approx(0.5)
    assert stats["Alpha (ann.)"] == pytest.approx(0.024)      # 0.002 x 12, beta not annualised
    assert stats["Ann. return"] == pytest.approx(r.mean() * 12)
    assert stats["Ann. volatility"] == pytest.approx(r.std() * np.sqrt(12))
    ex = r - rf_m
    assert stats["Sharpe ratio"] == pytest.approx(ex.mean() * 12 / (ex.std() * np.sqrt(12)))


def test_stats_table_blanks_benchmark_row(prices, rf):
    bt = s.run_backtest(prices, rf)
    for bench in ["Equal weight 5 assets", "SPY"]:
        tab = s.stats_table(bt, bench)
        assert tab.loc[bench, ["Alpha (ann.)", "Beta", "Information ratio"]].isna().all()
        assert tab.drop(index=bench).notna().all().all()
        assert tab.shape == (4, 7)


# 9 ------------------------------------------------------------------------
def test_cumulative_starts_at_one_a_month_early(prices, rf):
    bt = s.run_backtest(prices, rf)
    cum = s.cumulative(bt["returns"])
    assert cum.index[0] == pd.Timestamp("2006-12-31")
    assert (cum.iloc[0] == 1.0).all()
    assert len(cum) == len(bt["returns"]) + 1
    assert cum["SPY"].iloc[-1] == pytest.approx((1 + bt["returns"]["SPY"]).prod())


# 10 -----------------------------------------------------------------------
def test_drawdown_simple_case():
    idx = pd.date_range("2020-01-31", periods=3, freq="ME")
    r = pd.Series([0.10, -0.50, 0.20], index=idx)
    dd = s.drawdown(r)
    assert dd.min() == pytest.approx(-0.50)
    assert dd.iloc[0] == 0.0


# Data loading -------------------------------------------------------------
def _fake_yf(monkeypatch, frame):
    import sys
    import types
    monkeypatch.setitem(sys.modules, "yfinance",
                        types.SimpleNamespace(download=lambda *a, **k: frame))


def _daily_frame(drop=None):
    idx = pd.bdate_range("2006-01-02", "2026-11-04")
    close = pd.DataFrame(100.0, index=idx, columns=s.TICKERS)
    if drop:
        close[drop] = np.nan
    return pd.concat({"Close": close}, axis=1)


def test_load_prices_returns_month_ends_up_to_eval_end(monkeypatch):
    _fake_yf(monkeypatch, _daily_frame())
    px = s.load_prices()
    assert list(px.columns) == s.TICKERS
    assert px.index[-1] == pd.Timestamp(s.EVAL_END)      # partial November dropped
    assert px.index.is_month_end.all()


def test_load_prices_rejects_empty_and_incomplete_downloads(monkeypatch):
    _fake_yf(monkeypatch, pd.DataFrame())
    with pytest.raises(RuntimeError, match="No price data"):
        s.load_prices()
    _fake_yf(monkeypatch, _daily_frame(drop="IEF"))
    with pytest.raises(RuntimeError, match="IEF"):
        s.load_prices()
