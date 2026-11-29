"""Synthetic, offline test data shared by all tests (no network access)."""

import numpy as np
import pandas as pd
import pytest

import strategy as s


def make_prices(seed: int = 0) -> pd.DataFrame:
    """Random-walk monthly prices, Feb 2006 to Dec 2025 (the notebook's download period),
    labelled by the first day of the month as in the notebook."""
    idx = pd.date_range("2006-02-01", "2025-12-01", freq="MS")
    rng = np.random.default_rng(seed)
    monthly = rng.normal(0.005, 0.04, size=(len(idx), len(s.TICKERS)))
    return pd.DataFrame(100 * np.cumprod(1 + monthly, axis=0), index=idx, columns=s.TICKERS)


def make_tb3ms(level: float | None = None) -> pd.Series:
    """TB3MS as FRED delivers it: annualised %, dated on the 1st of each month.

    Without `level` the rate changes every month, so that timing errors show up."""
    idx = pd.date_range("2006-01-01", "2025-12-01", freq="MS")
    values = level if level is not None else 2.0 + np.sin(np.arange(len(idx)) / 7.0)
    return pd.Series(values, index=idx, name="TB3MS")


@pytest.fixture
def prices() -> pd.DataFrame:
    return make_prices()


@pytest.fixture
def tb3ms() -> pd.Series:
    return make_tb3ms()


@pytest.fixture
def rf(tb3ms) -> pd.Series:
    """The T-bill rate in % p.a., which is what run_backtest takes."""
    return tb3ms
