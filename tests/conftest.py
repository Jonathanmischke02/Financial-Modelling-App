"""Synthetic, offline test data shared by all tests (no network access)."""

import numpy as np
import pandas as pd
import pytest

import strategy as s


def make_prices(seed: int = 0) -> pd.DataFrame:
    """Random-walk month-end prices, 2006-02-28 to 2026-10-31 (like DBC's history)."""
    idx = pd.date_range("2006-02-28", "2026-10-31", freq="ME")
    rng = np.random.default_rng(seed)
    monthly = rng.normal(0.005, 0.04, size=(len(idx), len(s.TICKERS)))
    return pd.DataFrame(100 * np.cumprod(1 + monthly, axis=0), index=idx, columns=s.TICKERS)


def make_tb3ms(level: float = 2.4) -> pd.Series:
    """TB3MS as FRED delivers it: annualised %, dated on the 1st of each month."""
    idx = pd.date_range("2006-01-01", "2026-10-01", freq="MS")
    return pd.Series(level, index=idx, name="TB3MS")


@pytest.fixture
def prices() -> pd.DataFrame:
    return make_prices()


@pytest.fixture
def tb3ms() -> pd.Series:
    return make_tb3ms()


@pytest.fixture
def rf(tb3ms) -> pd.Series:
    return s.tb3ms_to_monthly(tb3ms)
