# Trend-Following Tactical Asset Allocation

Interactive backtest of a Faber (2007)-style trend-following portfolio, built as the optional
app for the group assignment of **2270 Financial Modeling** (Nova SBE, Master in Finance).

| | |
|---|---|
| **Live app** | <https://financial-modelling-app-upqnns8ncv55xr79gdcxyl.streamlit.app/> |
| **Moodle group** | AE |
| **Members** | Béla Benedict Driller, Marvin-Elias Düringer, Kira Fraunhoffer, Helena Greiner, Jonathan Mischke, Laura Zwinscher |

![Screenshot of the app](docs/app-screenshot.png)

## What the app does

The portfolio holds five asset classes through ETFs, each with a 20 % base weight:

| Ticker | Asset class |
|---|---|
| SPY | US equities |
| EFA | Developed markets ex-US equities |
| IEF | US Treasuries 7-10y |
| VNQ | US real estate (REITs) |
| DBC | Commodities |

At the end of every month, each asset's price is compared with the simple moving average of
its last 10 month-end prices. If the price is above the average, the asset is held at 20 %
during the following month; otherwise that 20 % is held in cash at the 3-month T-bill rate.
The strategy targets US endowments and foundations: long-horizon investors with annual
payouts, for whom deep drawdowns are costly and who need a transparent, mechanical rule.

The app lets the user change the key assumptions (moving-average window, transaction costs,
start of the evaluation) in a panel on the left and immediately see the value of USD 1, the
key figures, a comparison with the benchmarks, the cumulative performance, the drawdowns,
the calendar-year returns, the allocation over time, the current positioning and the full
table of performance measures (Table 1 of the notebook). The monthly returns can be
downloaded as a CSV file. Whenever the window or the costs differ from the prospectus, the
app also runs the prospectus settings over the same period and shows them next to the
scenario: a dashed line in the cumulative and drawdown charts and the change under each key
figure. A later start alone keeps the prospectus rule over a shorter period. Everything is
compared with two benchmarks:

1. **Equal-weight 20%** – the same five ETFs at 20 % each, rebalanced monthly, without
   the trend filter. This isolates the effect of the filter.
2. **SPY** – the US equity market.

`strategy.py` holds the code of the group's notebook (a copy is in
[`notebook/`](notebook/2270_FM_TAA_backtest.ipynb)). Its two functions (`run_strategy`,
`perf_stats`) are copied character for character, which an automated test checks on every
push. The other cells are copied into small
functions, with the start date as an input, plus a few additions for the app:
`run_backtest`, clear error messages when a download fails and reading the FRED key from
the app's secrets. The app adds no performance calculation of its own: every return, risk
and performance measure comes from `strategy.py`. `app.py` only derives display figures
from these results, such as the total return, turnover per year or the distance from the
moving average. With the default inputs, the app shows the numbers of Table 1 in the
notebook and of the prospectus. Yahoo Finance revises adjusted prices slightly over time, so
a later run can differ in the last decimal.

## Inputs

| Input | Range | Default |
|---|---|---|
| Moving-average window | 3–12 months | 10 months |
| Transaction costs | 0–50 bp per unit of turnover, in steps of 5 bp | 10 bp |
| Start of evaluation | Jan 2007 – Dec 2020 (end fixed at Dec 2025) | Jan 2007 |
| Logarithmic axis for the cumulative chart (a switch above the chart; display only, returns are always simple returns) | on / off | off |

Four quick scenarios set the inputs with one click: Prospectus, 6 months, 12 months and
50 bp costs. Each of them also sets the start back to Jan 2007.

## Data sources

Both are retrieved through APIs on the first page view and then cached for 24 hours. No
data files are stored in this repository.

- **Prices:** monthly adjusted close (dividends and splits) from Yahoo Finance via
  [`yfinance`](https://github.com/ranaroussi/yfinance), February 2006 to December 2025.
- **Cash and risk-free rate:** 3-Month Treasury Bill Secondary Market Rate (`TB3MS`) from
  [FRED](https://fred.stlouisfed.org/series/TB3MS), Federal Reserve Bank of St. Louis,
  through the FRED API (`fredapi`), exactly as in the notebook. The deployed app uses the
  group's own FRED key, the same one as the notebook. The key is kept as a secret of the
  deployment and is not stored in this public repository.

## Run locally

Tested with Python 3.12 (the dependencies need Python 3.11 or newer).

```bash
git clone https://github.com/Jonathanmischke02/Financial-Modelling-App.git
cd Financial-Modelling-App

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

On Windows:

- In PowerShell, `.venv\Scripts\activate` may be blocked by the execution policy. Run
  `Set-ExecutionPolicy -Scope Process Bypass` first, or use the Command Prompt (cmd).
- Clone into a short path such as `C:\src`. Streamlit contains deeply nested files, and
  `pip install` fails with "file name too long" in deep folders unless long paths are
  enabled in Windows.

The deployed app needs no setup: it already has the group's FRED key. Because that key is
not published here, a local copy needs a key in the file `.streamlit/secrets.toml` (it is
git-ignored). Group members use the group's key from the notebook; anyone else can get a
[FRED API key](https://fred.stlouisfed.org/docs/api/api_key.html) free of charge:

```toml
FRED_API_KEY = "your-key"
```

On Streamlit Community Cloud, the same line is stored in the app's *Settings → Secrets*.

Then start the app:

```bash
streamlit run app.py
```

The local copy opens at <http://localhost:8501>.

## Run the tests

The tests use synthetic data and need no internet connection.

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Files

| File | Content |
|---|---|
| `app.py` | The page: inputs, layout and wording. No performance calculations; only display figures derived from the results of `strategy.py`. |
| `ui/tokens.py` | Design tokens: colours, fonts, series names. |
| `ui/theme.py` | Fonts and CSS for Streamlit's built-in widgets. |
| `ui/charts.py` | The four Altair charts (cumulative performance, drawdowns, calendar-year returns, allocation), in the colours of the notebook's figures. |
| `ui/components.py` | Custom HTML parts: headline figure, comparison bars, table of all measures, position tiles. |
| `ui/fresh.py` | Reloads the app's own modules after a new version is deployed, so that the page never mixes old and new code. |
| `strategy.py` | All calculations: data loading, signal, weights, backtest, performance measures. This is the notebook's code, plus `run_backtest` and the error messages for the app. |
| `notebook/2270_FM_TAA_backtest.ipynb` | Copy of the group's notebook with its saved outputs, identical to the submitted one except that the FRED key is replaced by `YOUR_FRED_API_KEY`. To run it, enter your own key in the parameters cell. |
| `tests/test_notebook_sync.py` | Compares `strategy.py` with the notebook copy in `notebook/`: the two functions must be identical, the parameters equal, and the notebook's lines present. Runs on every push on GitHub and fails if the copy is missing or contains the group's own key (any other key is fine). |
| `tests/test_strategy.py` | Tests of the calculations (no look-ahead, timing of the T-bill rate, costs, alpha/beta, drawdown, …). |
| `tests/test_app.py` | End-to-end tests of the app with `streamlit.testing`. |
| `tests/conftest.py` | Synthetic prices and T-bill rates for the tests, so that they need no internet connection. |
| `requirements.txt` | Dependencies of the app. |
| `requirements-dev.txt` | Dependencies of the app plus `pytest`. |
| `pytest.ini` | Settings for `pytest`. |
| `.github/workflows/tests.yml` | Runs the tests on GitHub after every push. |
| `.streamlit/config.toml` | Streamlit theme settings (colours, fonts). |
| `docs/app-screenshot.png` | Screenshot of the app shown above. |

## Methodology

| Topic | Assumption |
|---|---|
| Sample | Prices from February 2006 (DBC starts trading on 3 Feb 2006) to December 2025. Evaluation from January 2007 to December 2025, 228 months: the 10-month average needs ten months of prices first (February to November 2006), and the evaluation starts in January 2007 so that it covers full calendar years. The dates are constants in `strategy.py`. |
| Frequency | Monthly. Month-end adjusted close prices; monthly simple returns. As in the notebook, each month is labelled by its first day (`2008-10-01` = end of October 2008). |
| Signal timing | The signal at the end of month *t* sets the weights for month *t+1* (`w = W_BASE * signal.shift(LAG)` with `W_BASE` = 20 % and `LAG` = 1 month). Decisions use only information available at the time. |
| Warm-up | While the moving average is undefined, there is no signal. The evaluation starts in the first month in which every asset has a weight (February 2007 for a 12-month average). |
| Cash and risk-free rate | TB3MS is an annualised percentage; it is converted to a monthly return with ÷ 100 ÷ 12. Month *t* earns the rate of month *t−1*, which is known when the month starts. |
| Annualisation | Mean × 12, volatility × √12. CAGR is the geometric return per year. |
| Sharpe ratio | Annualised mean excess return ÷ annualised standard deviation of excess returns. |
| Beta and alpha | Measured against SPY on monthly excess returns: beta = covariance of the portfolio's and SPY's excess returns ÷ variance of SPY's excess return, alpha = mean excess return − beta × SPY's mean excess return. Alpha is annualised (× 12); beta is not annualised. |
| Information ratio | Annualised mean active return ÷ annualised tracking error, against the equal-weight benchmark. |
| Maximum drawdown | Largest decline of the growth-of-1 series from its previous high-water mark, shown as a positive loss in the key figures and tables (the drawdown chart plots it below zero). |
| Transaction costs | 10 bp per unit of turnover in the prospectus (0–50 bp in the app), turnover = Σ\|weight in *t* − weight in *t−1*\| over the five ETFs. Only the switches caused by the signal are charged. The small trades that bring drifting weights back to 20 %, the initial purchase and T-bill trades are not charged; the benchmarks carry no costs. |
| Cumulative chart | Growth of 1. All series start at 1 one month before the first return. |

## Use of generative AI

**Tools:** Claude (Anthropic), including Claude Code, and ChatGPT (OpenAI).

**Purpose:** Claude helped plan the structure of the notebook, write and explain the code
and the markdown explanations, and draft, structure and lay out the prospectus. Claude Code
helped build the optional Streamlit app (page, charts, automated tests and README). ChatGPT
helped review and edit the prospectus text and reconcile figures in the prospectus with the
saved notebook outputs.

The strategy itself (the 10-month trend rule, the five asset classes, the benchmarks and the
target client) was formulated by the group; AI helped to word and structure its
justification, not to generate the idea.

**How the outputs were checked:** The group reviewed every code cell and explanation.
Section 14 tests the model in six independent ways (timing test, hand calculation of one
month, pipeline test against the benchmark, recomputation with quantstats, look-ahead test,
simple vs. log returns), and Section 15 cross-checks the alpha regression with numpy. Every
number in the prospectus was traced back to a table saved by the notebook. The app copies
run_strategy and perf_stats from the notebook, and an automated test in the app repository
checks that they are identical.

## Reference

Faber, M. T. (2007). A Quantitative Approach to Tactical Asset Allocation. *The Journal of
Wealth Management*, 9(4), 69–79.

---

Hypothetical backtest prepared for a university project. Past performance does not predict
future returns. This is not investment advice.
