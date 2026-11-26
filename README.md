# Trend-Following Tactical Asset Allocation

Interactive backtest of a Faber (2007)-style trend-following portfolio, built as the optional
app for the group assignment of **2270 Financial Modeling** (Nova SBE, Master in Finance).

| | |
|---|---|
| **Live app** | `<STREAMLIT_APP_URL>` |
| **Moodle group** | AE |
| **Members** | Béla Benedict Driller, Marvin Elias Düringer, Kira Fraunhoffer, Helena Greiner, Jonathan Mischke, Laura Zwinscher |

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

The app lets the user change the key assumptions and immediately see the performance
measures, the cumulative performance, the drawdowns, the allocation over time and the
current positioning, compared with two
benchmarks:

1. **Equal weight 5 assets** – the same five ETFs at 20 % each, rebalanced monthly, without
   the trend filter. This isolates the effect of the filter.
2. **SPY** – buy and hold.

With the default inputs, the app shows the numbers reported in the group's prospectus and
notebook.

## Inputs

| Input | Range | Default |
|---|---|---|
| Moving-average window | 3–12 months | 10 months |
| Transaction costs | 0–50 bp per unit of one-way turnover | 10 bp |
| Start of evaluation | Jan 2007 – Dec 2021 (end fixed at Oct 2026) | Jan 2007 |
| Benchmark for alpha, beta and information ratio | Equal weight 5 assets / SPY | Equal weight 5 assets |
| Logarithmic scale for the cumulative chart (display only) | on / off | on |

## Data sources

Both are retrieved through public APIs when the app starts and cached for 24 hours. No data
files are stored in this repository and no API key is needed.

- **Prices:** adjusted close (dividends and splits) from Yahoo Finance via
  [`yfinance`](https://github.com/ranaroussi/yfinance), sampled at month end.
- **Risk-free rate:** 3-Month Treasury Bill Secondary Market Rate (`TB3MS`) from
  [FRED](https://fred.stlouisfed.org/series/TB3MS), Federal Reserve Bank of St. Louis.

## Run locally

Requires Python 3.12 or newer.

```bash
git clone https://github.com/Jonathanmischke02/Financial-Modelling-App.git
cd Financial-Modelling-App

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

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
| `ui/charts.py` | The four Altair charts. |
| `ui/components.py` | Custom HTML parts: masthead, performance table, positioning cards. |
| `strategy.py` | All calculations: data loading, signal, weights, backtest, performance measures. Single source of truth, shared with the notebook. |
| `tests/test_strategy.py` | Tests of the calculations (no look-ahead, risk-free alignment, costs, alpha/beta, drawdown, …). |
| `tests/test_app.py` | End-to-end tests of the app with `streamlit.testing`. |
| `requirements.txt` | Dependencies of the app. |
| `requirements-dev.txt` | Dependencies of the app plus `pytest`. |
| `.streamlit/config.toml` | Streamlit theme settings (colours, fonts). |

## Methodology

| Topic | Assumption |
|---|---|
| Sample | Data downloaded from 2006-01-01. Evaluation from 2007-01-31 to 2026-10-31 (DBC starts trading in February 2006, and the signal needs a 10-month warm-up). The dates are constants in `strategy.py`. |
| Frequency | Monthly. Month-end adjusted close prices; monthly simple returns. |
| Signal timing | The signal at the end of month *t* sets the weights for month *t+1* (`weights = 0.2 * signal.shift(1)`). Decisions use only information available at the time. |
| Warm-up | While the moving average is undefined, there is no signal. The evaluation starts in the first month in which every asset has a lagged signal. |
| Risk-free rate | TB3MS is an annualised percentage; it is converted to a monthly return with ÷ 100 ÷ 12 and re-dated from the first day of the month to the month end. Cash in month *t* earns the TB3MS value of month *t*. |
| Annualisation | Mean × 12, volatility × √12, arithmetic mean. |
| Sharpe ratio | Annualised mean excess return ÷ annualised standard deviation of excess returns. |
| Alpha and beta | OLS regression of monthly excess returns on the excess returns of the benchmark. Alpha is annualised (× 12); beta is not annualised. |
| Information ratio | Annualised mean active return (portfolio − benchmark) ÷ annualised tracking error. |
| Maximum drawdown | Largest decline of the growth-of-1 series from its previous high-water mark. |
| Transaction costs | 10 bp per unit of one-way turnover in the risky assets. Turnover at the start of month *t* is Σ\|target weight − drifted weight at the end of *t−1*\|; the first month includes the initial purchase. Charged to the strategy and to the equal-weight benchmark; SPY buy-and-hold has no costs. |
| Cumulative chart | Growth of 1. All series start at 1 one month before the first return. |

## Use of generative AI

- **Tool:** Claude Code (Anthropic).
- **Purpose:** writing the app (`app.py`), the automated tests, the repository setup and this
  README from the group's written specification of the strategy and its calculation
  assumptions. The strategy, the assets, the benchmarks and the assumptions were chosen by
  the group.
- **How the output was checked:** automated tests of every calculation on synthetic data
  (for example: a price shock in month *t* must not change the weight held in month *t*; an
  all-cash portfolio must earn exactly the risk-free rate; a constructed series must return
  the known alpha and beta); a run on live data with plausibility checks (cash share rises
  in 2008–09, the strategy's drawdown is far smaller than the benchmarks'); `<TO BE COMPLETED
  BY THE GROUP: comparison of the app's default table with the notebook, code review>`.

## Reference

Faber, M. T. (2007). A Quantitative Approach to Tactical Asset Allocation. *The Journal of
Wealth Management*, 9(4), 69–79.

---

Hypothetical backtest prepared for a university project. Past performance does not predict
future returns. This is not investment advice.
