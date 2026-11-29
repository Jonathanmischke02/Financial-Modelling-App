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
| IEF | US Treasuries 7–10 years |
| VNQ | US real estate (REITs) |
| DBC | Commodities |

At the end of every month, each asset's price is compared with the simple moving average of
its last 10 month-end prices. If the price is above the average, the asset is held at 20 %
during the following month; otherwise that 20 % is held in cash at the 3-month T-bill rate.
The strategy targets pension funds and endowments: long-horizon investors for whom deep
drawdowns are costly and who need a transparent, mechanical rule.

The app lets the user change the key assumptions in a panel on the left and immediately
see the value of USD 1, the key figures, the cumulative performance, the drawdowns, the
calendar-year returns, the allocation over time and the current positioning. Whenever an
input differs from the prospectus, the app also runs the prospectus settings over the same
period and shows them next to the scenario: a dashed line in the charts and the change
under each key figure. Everything is compared with two benchmarks:

1. **Equal-weight 20%** – the same five ETFs at 20 % each, rebalanced monthly, without
   the trend filter. This isolates the effect of the filter.
2. **SPY** – the US equity market.

`strategy.py` holds the code of the group's backtest notebook, copied unchanged: the
notebook's two functions (`run_strategy`, `perf_stats`) character for character, and its
other cells line for line inside small functions. The app has no calculation of its own. With
the default inputs, the app shows the numbers of Table 1 in the notebook and the
prospectus. Yahoo Finance revises adjusted prices slightly over time, so a later run can
differ in the last decimal.

## Inputs

| Input | Range | Default |
|---|---|---|
| Moving-average window | 3–12 months | 10 months |
| Transaction costs | 0–50 bp per unit of turnover | 10 bp |
| Start of evaluation | Jan 2007 – Dec 2020 (end fixed at Dec 2025) | Jan 2007 |
| Logarithmic axis for the cumulative chart (display only; returns are always simple returns) | on / off | off |

Four quick scenarios set the inputs with one click: Prospectus, 6 months, 12 months and
50 bp costs.

## Data sources

Both are retrieved through APIs when the app starts and cached for 24 hours. No data
files are stored in this repository.

- **Prices:** monthly adjusted close (dividends and splits) from Yahoo Finance via
  [`yfinance`](https://github.com/ranaroussi/yfinance), February 2006 to December 2025.
- **Cash and risk-free rate:** 3-Month Treasury Bill Secondary Market Rate (`TB3MS`) from
  [FRED](https://fred.stlouisfed.org/series/TB3MS), Federal Reserve Bank of St. Louis,
  through the FRED API (`fredapi`), exactly as in the notebook. The deployed app uses the
  group's own FRED key, the same one as the notebook. The key is kept as a secret of the
  deployment and is not stored in this public repository.

## Run locally

Requires Python 3.12 or newer.

```bash
git clone https://github.com/Jonathanmischke02/Financial-Modelling-App.git
cd Financial-Modelling-App

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

The deployed app needs no setup: it already has the group's FRED key. Because that key is
not published here, a local copy needs a key in the file `.streamlit/secrets.toml` (it is
git-ignored). Group members use the group's key from the notebook; anyone else can get a
[FRED API key](https://fred.stlouisfed.org/docs/api/api_key.html) free of charge:

```toml
FRED_API_KEY = "your-key"
```

Then start the app:

```bash
streamlit run app.py
```

On Streamlit Community Cloud, the same line is stored in the app's *Settings → Secrets*.

The app opens at <http://localhost:8501>.

## Run the tests

The tests use synthetic data and need no internet connection.

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Files

| File | Content |
|---|---|
| `app.py` | The page: inputs, layout and wording. Contains no financial calculations. |
| `ui/tokens.py` | Design tokens: colours, fonts, series names. |
| `ui/theme.py` | Fonts and CSS for Streamlit's built-in widgets. |
| `ui/charts.py` | The four Altair charts (cumulative performance, drawdowns, calendar-year returns, allocation), in the colours of the notebook's figures. |
| `ui/components.py` | Custom HTML parts: headline figure, comparison bars, table of all measures, position tiles. |
| `strategy.py` | All calculations: data loading, signal, weights, backtest, performance measures. This is the notebook's code, copied unchanged. |
| `tests/test_notebook_sync.py` | Compares `strategy.py` with the notebook: the two functions must be identical, the parameters equal, and the notebook's lines present. Runs where the notebook file is available (it is not in this repository because it contains the group's FRED key). |
| `tests/test_strategy.py` | Tests of the calculations (no look-ahead, timing of the T-bill rate, costs, alpha/beta, drawdown, …). |
| `tests/test_app.py` | End-to-end tests of the app with `streamlit.testing`. |
| `requirements.txt` | Dependencies of the app. |
| `requirements-dev.txt` | Dependencies of the app plus `pytest`. |
| `.streamlit/config.toml` | Streamlit theme settings (colours, fonts). |

## Methodology

| Topic | Assumption |
|---|---|
| Sample | Prices from February 2006 (DBC starts trading on 3 Feb 2006) to December 2025. Evaluation from January 2007 to December 2025, 228 months: the 10-month average needs ten months of prices first. The dates are constants in `strategy.py`. |
| Frequency | Monthly. Month-end adjusted close prices; monthly simple returns. As in the notebook, each month is labelled by its first day (`2008-10-01` = end of October 2008). |
| Signal timing | The signal at the end of month *t* sets the weights for month *t+1* (`weights = 0.2 * signal.shift(1)`). Decisions use only information available at the time. |
| Warm-up | While the moving average is undefined, there is no signal. The evaluation starts in the first month in which every asset has a weight (February 2007 for a 12-month average). |
| Cash and risk-free rate | TB3MS is an annualised percentage; it is converted to a monthly return with ÷ 100 ÷ 12. Month *t* earns the rate of month *t−1*, which is known when the month starts. |
| Annualisation | Mean × 12, volatility × √12. CAGR is the geometric return per year. |
| Sharpe ratio | Annualised mean excess return ÷ annualised standard deviation of excess returns. |
| Beta and alpha | Measured against SPY on monthly excess returns: beta = covariance ÷ variance of SPY's excess return, alpha = mean excess return − beta × SPY's mean excess return. Alpha is annualised (× 12); beta is not annualised. |
| Information ratio | Annualised mean active return ÷ annualised tracking error, against the equal-weight benchmark. |
| Maximum drawdown | Largest decline of the growth-of-1 series from its previous high-water mark, shown as a positive loss. |
| Transaction costs | 10 bp per unit of turnover, turnover = Σ\|weight in *t* − weight in *t−1*\| over the five ETFs. Only the switches caused by the signal are charged. The small trades that bring drifting weights back to 20 %, the initial purchase and T-bill trades are not charged; the benchmarks carry no costs. |
| Cumulative chart | Growth of 1. All series start at 1 one month before the first return. |

## Use of generative AI

- **Tool:** Claude Code (Anthropic).
- **Purpose:** coding assistance. We built the app with the help of Claude Code: it
  helped write the page (`app.py`), the charts, the automated tests and this README,
  following our instructions and our notebook. The strategy, the assets, the benchmarks
  and the assumptions were chosen by the group.
- **How the output was checked:** the calculations are not AI-written: `strategy.py`
  contains the code of the group's notebook, and an automated test fails if the two
  differ. Further automated tests on synthetic data (for example: a price shock in month
  *t* must not change the weight held in month *t*; an all-cash portfolio must earn
  exactly the risk-free rate; a constructed series must return the known alpha and beta).
  On the notebook's data the app reproduces Table 1 and the window comparison of the
  notebook exactly.

## Reference

Faber, M. T. (2007). A Quantitative Approach to Tactical Asset Allocation. *The Journal of
Wealth Management*, 9(4), 69–79.

---

Hypothetical backtest prepared for a university project. Past performance does not predict
future returns. This is not investment advice.
