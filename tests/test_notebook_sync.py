"""strategy.py must hold the notebook's code, unchanged.

These tests read the group's notebook and compare it with strategy.py. The notebook is
not part of the public repository (it contains the group's FRED key), so the tests are
skipped where the file is missing, for example on GitHub. Run them locally after every
change to the notebook or to strategy.py:

    pytest tests/test_notebook_sync.py
"""

import inspect
import json
import re
from pathlib import Path

import pytest

import strategy as s

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = sorted((ROOT / "Context").glob("Group*AE*.ipynb"))     # any spelling of the file name

pytestmark = pytest.mark.skipif(not NOTEBOOKS, reason="the group's notebook is not in Context/")


@pytest.fixture(scope="module")
def notebook_code() -> list[str]:
    nb = json.loads(NOTEBOOKS[-1].read_text(encoding="utf-8"))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def _cell(code: list[str], text: str) -> str:
    return next(c for c in code if text in c)


def _lines(source: str) -> list[str]:
    """Code lines without indentation and blank lines (the app wraps cells in functions)."""
    return [line.strip() for line in source.splitlines() if line.strip()]


def test_perf_stats_is_identical(notebook_code):
    assert inspect.getsource(s.perf_stats).rstrip() == _cell(notebook_code, "def perf_stats").rstrip()


def test_run_strategy_is_identical(notebook_code):
    cell = _cell(notebook_code, "def run_strategy")
    in_notebook = cell[cell.index("def run_strategy"):cell.index("net_check")].rstrip()
    assert inspect.getsource(s.run_strategy).rstrip() == in_notebook


def test_parameters_are_identical(notebook_code):
    namespace: dict = {}
    exec(_cell(notebook_code, "ASSETS = {"), namespace)       # the notebook's parameter cell
    for name in ["ASSETS", "TICKERS", "DATA_START", "DATA_END", "EVAL_START", "EVAL_END",
                 "SMA_WINDOW", "W_BASE", "LAG", "TC", "RF_SERIES"]:
        assert getattr(s, name) == namespace[name], name


# notebook cell (found by a text it contains) -> function in strategy.py that wraps it.
# Every code line of the cell that is listed here must appear unchanged in the function.
WRAPPED_CELLS = [
    ("raw = yf.download", s.load_prices, [
        "raw = yf.download(TICKERS, start=DATA_START, end=DATA_END,",
        "interval='1mo', auto_adjust=True, progress=False)",
        "prices = raw['Close'][TICKERS].copy()      # adjusted close, columns in our order",
        "if prices.index.tz is not None:",
        "prices.index = prices.index.tz_localize(None)",
        "prices.index = prices.index.to_period('M').to_timestamp()",
        "prices.index.name = 'Date'",
    ]),
    ("missing_after_feb06 =", s.load_prices, [
        "missing_after_feb06 = prices.loc['2006-03-01':].isna().sum().sum()",
        "assert missing_after_feb06 == 0, f'Unexpected missing prices after Feb 2006: {missing_after_feb06}'",
    ]),
    ("fred = Fred(", s.load_tb3ms, [
        "fred = Fred(api_key=FRED_API_KEY)",
        "tb3ms = fred.get_series(RF_SERIES, observation_start='2006-01-01', observation_end=EVAL_END)",
        "tb3ms.index = tb3ms.index.to_period('M').to_timestamp()   # same monthly labels as prices",
        "tb3ms.name = 'TB3MS'",
    ]),
    ("rf_annual = tb3ms.reindex", s.returns_and_rf, [
        "rf_annual = tb3ms.reindex(prices.index)          # same months as prices, in % p.a.",
    ]),
    ("rets = prices / prices.shift(1) - 1", s.returns_and_rf, [
        "rets = prices / prices.shift(1) - 1        # simple monthly returns of each ETF",
        "rf = rf_annual.shift(1) / 100 / 12         # monthly cash return (rate known at the start of the month)",
        "rf.name = 'rf'",
    ]),
    ("sma = prices.rolling(window=SMA_WINDOW).mean()", s.trend_signal, [
        "sma = prices.rolling(window=SMA_WINDOW).mean()            # 10-month simple moving average",
        "signal = (prices > sma).astype(int).where(sma.notna())    # 1 = above trend, 0 = below, NaN = not enough data yet",
    ]),
    ("ret_ew  = rets.mean(axis=1)", s.run_backtest, [
        "ret_ew  = rets.mean(axis=1)                                 # 20% in each ETF, no filter",
        "ret_spy = rets['SPY']                                       # US equity market",
    ]),
    ("R = pd.DataFrame({", s.run_backtest, [
        "R = pd.DataFrame({",
        "'Strategy (net)':   ret_strategy_net,",
        "'Strategy (gross)': ret_strategy_gross,",
        "'Equal-weight 20%': ret_ew,",
        "'SPY':              ret_spy,",
        "assert R.notna().all().all() and rf_eval.notna().all(), 'Missing returns in the evaluation period'",
    ]),
    ("growth = (1 + R).cumprod()", s.cumulative_performance, [
        "growth = (1 + R).cumprod()",
        "growth = growth.sort_index()",
    ]),
    ("hwm = growth.cummax()", s.drawdowns, [
        "hwm = growth.cummax()               # high-water mark",
        "dd = (hwm - growth) / hwm           # drawdown (positive number = loss since the peak)",
    ]),
    ("stats = pd.DataFrame({col: perf_stats", s.performance_table, [
        "stats = pd.DataFrame({col: perf_stats(R[col], rf_eval, R['SPY'], R['Equal-weight 20%'])",
        "for col in R.columns})",
    ]),
    ("calendar = (1 + R).groupby", s.calendar_year_returns, [
        "calendar = (1 + R).groupby(R.index.year).prod() - 1",
        "calendar.index.name = 'Year'",
    ]),
]


@pytest.mark.parametrize("marker, function, lines", WRAPPED_CELLS,
                         ids=[f"{f.__name__}:{m[:28]}" for m, f, _ in WRAPPED_CELLS])
def test_wrapped_cells_use_the_notebook_lines(notebook_code, marker, function, lines):
    in_notebook = _lines(_cell(notebook_code, marker))
    in_app = _lines(inspect.getsource(function))
    for line in lines:
        assert line in in_notebook, f"no longer in the notebook: {line}"
        assert line in in_app, f"missing in strategy.{function.__name__}: {line}"


def test_strategy_has_no_other_calculation_functions():
    """Every function in strategy.py is either notebook code or the one app wrapper."""
    functions = {name for name, obj in vars(s).items()
                 if inspect.isfunction(obj) and obj.__module__ == s.__name__}
    assert functions == {"load_prices", "load_tb3ms", "returns_and_rf", "trend_signal",
                         "run_strategy", "cumulative_performance", "drawdowns", "perf_stats",
                         "performance_table", "calendar_year_returns", "run_backtest"}


def test_app_py_contains_no_formulas():
    """app.py may format and lay out numbers, but the calculations live in strategy.py."""
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    for forbidden in [r"\.rolling\(", r"\.cumprod\(", r"\.cummax\(", r"\.std\(", r"\.cov\(",
                      r"\.var\(", r"np\.sqrt", r"\.pct_change\(", r"\.shift\("]:
        assert not re.search(forbidden, source), f"calculation in app.py: {forbidden}"
