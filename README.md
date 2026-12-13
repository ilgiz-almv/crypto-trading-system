# crypto-trading-system

An automated trading system for Binance USDT-M perpetual futures (BTCUSDT), built and run in
2023-2024. I did the whole chain alone:

- **data engineering:** ingestion from the Binance REST API into a local CSV store (39 symbols,
  about 680 MB);
- **analytics and ML research:** an order-flow feature engine, a bar-by-bar backtest, a threshold
  search and ML trade filters;
- **software:** rule-based signals, risk-based position sizing, and order execution with persisted
  state;
- **live operation:** a 5-minute live loop that placed real orders in 2024.

This repository is a record of the engineering and the research, including a negative research
result (see [Outcome](#outcome)). It is not a strategy to copy. The code is published as last saved
(one module, `binance_API_func.py`, was edited in Mar 2025; see
[About this publication](#about-this-publication)).

## What this repository shows

| Claim | Evidence |
|---|---|
| Binance REST ingestion with retries, close-time bar stamps, gap and NaN/zero checks, and per-symbol logs | `system/binance_API_func.py`: `get_klines_data`, `data_preparation`, `check_and_fill_time_steps`, `get_sumOpenInterest`, `get_data_last_raw` |
| An incremental CSV store for 39 symbols (1.8 M kline rows, 3.2 M distinct open-interest rows, 4,616 order-book snapshots) | `update_klines_and_OI` in `system/binance_API_func.py`; `docs/data-inventory.md`; `data/sample/` |
| Order-flow features (92 of them used by the ML experiments) in one module: batch functions for research and the live loop's full refresh, separate last-row functions for live updates | `system/calc_indicators.py`: `calc_all_indicators`, `calc_all_indicators_last_row`; `data/sample/indicators_*.csv` |
| Rule-based long/short triggers with thresholds mined from backtest results | `trigger_long_calc`, `trigger_short_calc`, `check_new_trade` in `system/calc_indicators.py` |
| Fee-aware, risk-based position sizing with ATR stops | `system/trade_features_func.py` |
| Order execution as a status state machine with persisted trade state and crash recovery | `open_orders`, `update_orders_info`, `cancel_orders`, `close_orders` in `system/binance_API_func.py`; the trade loop in `system/money_generation.py` |
| A 5-minute live loop with a 30-minute sub-cycle, one-minute order-book recording, reconnect mode and clock resync | `system/money_generation.py`; `docs/architecture.md` |
| A bar-by-bar backtest, threshold mining and ML trade filters, with their results and limits | `research/algo_trading_dev_2.0.ipynb`; `docs/research/backtest-and-ml-results.md` |
| Live operation with real orders in 2024, and what was not kept | `docs/live-operation-evidence.md` |
| Multi-panel indicator charts used for manual analysis | `system/graphs_func.py`; `research/graphs_30m_norm.ipynb`; `research/tradingview/signal_overlay.pine`; `docs/research/manual-analysis-method.md` |
| Order-flow hypotheses and how they map to features | `docs/research/hypotheses.md` |

## Architecture

```
Binance REST (spot + USDT-M perps; polled, no websockets)
   |  klines 5m/30m with taker-buy volume | open interest 5m | depth snapshots | orders
   v
INGESTION ---> CSV STORE (hist_data/<SYMBOL>/..., bars stamped at close time)
                  |
                  v
               FEATURES (batch for research, last-row for live)
                  |                          \
                  v                           v
               SIGNALS (long/short)        CHARTS (manual analysis)
                  v
               RISK & SIZING (ATR stop, 2R target, time limit, fees)
                  v
               EXECUTION & STATE (entry, stop, take-profit; trade table on disk)
                  ^
LIVE LOOP: every 5 min new bar -> features -> signal -> manage open trades; depth every minute
RESEARCH LOOP: backtest -> label trades -> threshold search / ML -> thresholds back into triggers
```

The full data flow, the module list with original file dates, the live-loop cycle and the design
decisions are in [`docs/architecture.md`](docs/architecture.md).

## Timeline

| When | What | Evidence |
|---|---|---|
| Jun-Aug 2023 | First Binance API scripts (candles and open interest to CSV), first order-handling code | Not published, because the early scripts contain hard-coded API keys. A robot-format client order ID from Jul 2023 (replaced by a placeholder here) survives in a helper script (`docs/live-operation-evidence.md`, item 4). |
| Jun 2023 - Apr 2024 | Order-flow hypotheses (three idea documents) | `docs/research/hypotheses.md` |
| Feb-Sep 2024 | Main build: data store, features, triggers, risk, execution, live loop, backtest, ML | Ingestion logs start 19 Feb 2024; published code last saved Jan-Sep 2024, one module Mar 2025 (`docs/architecture.md`); backtest data ends 11 Sep 2024 |
| Apr-May 2024 | Written method for reading the features in manual chart analysis | `docs/research/manual-analysis-method.md` |
| 2024 | Live operation with real orders | `docs/live-operation-evidence.md` |
| Sep 2024 - Jun 2025 | Activity drops; occasional data refreshes | Log volume by month in `docs/data-inventory.md` |
| Mar 2025 | Cleaned extract published as `binance_utils`; the plotting code published separately as `trading_indicators_dashboard` | `binance_utils` is the first two commits of this repository; `trading_indicators_dashboard` was a separate repository |
| Oct 2025 | Charter and architecture for the next iteration (not built) | [The next iteration](#the-next-iteration-designed-in-oct-2025-not-built) |
| Dec 2026 | This publication | The last commits |

## Data infrastructure

- **Source:** Binance REST through `python-binance`, polled. Spot and perpetual klines at 5 and 30
  minutes, with trade count and taker-buy volume. 5-minute open-interest history. Order-book depth
  once a minute while the live loop ran (spot 5,000 levels, perp 1,000).
- **Store:** CSV files with a `;` separator and a UTC `time_UTC` index. Bars are stamped at their
  close time, so 5m and 30m bars can be joined without using a bar before it closed. New data is
  appended in date-named chunks. Slow features are cached.
- **Size:** 678,721,198 bytes (about 680 MB, 647 MiB) in 40 symbol folders (39 with data). 226 kline
  files with 1,809,698 rows (38 symbols). 514 open-interest files with 3,201,294 distinct rows
  (23 symbols; 3,839,575 rows including overlapping chunks). 4,616 order-book snapshots
  (12-18 Jul 2024). BTCUSDT 5m has 345,048 bars, 1 Jun 2021 - 11 Sep 2024. BTCUSDT 30m has
  95,327 bars, 1 Oct 2019 - 8 Mar 2025.
- **Quality handling:** retries on every request (5-10 attempts); a check of the expected time grid
  that logs the share of missing bars; NaN/zero checks per column; linear interpolation of gaps;
  rounding to the precision seen in the data; one log per symbol (342,188 records, Feb 2024 - Jun 2025).
- **Order-book timing:** each snapshot stores the client time before and after the requests and the
  server time. Median request time was 1.25 s. Median server-minus-client offset was -0.025 s.

Details and per-symbol tables: [`docs/data-inventory.md`](docs/data-inventory.md). The dataset
itself is not published. Samples are in `data/sample/`.

## Features

All in `system/calc_indicators.py`. "Delta" is taker buy volume minus taker sell volume in a bar. A
`_d` suffix means the perpetual market; no suffix means spot.

- **Delta and CVD** (cumulative delta), separately for spot and perp. Delta relative to volume.
- **Normalised delta** (delta divided by its rolling standard deviation over 15 days on 5m bars or
  30 days on 30m bars), split into positive and negative parts.
- **Log-volume z-scores** for spot and perp.
- **Premium index:** perp typical price against spot typical price, in %, plus its z-score.
- **ATR:** 24-bar mean of the perp high-low range (a simple range average, not Wilder's true range).
- **Rolling sums** of the above over 2 and 6 hours (5m bars) and 12 and 36 hours (30m bars). Price
  change sums over up to 48 hours.
- **Spot-perp CVD correlation** over the same windows.
- **Perp-spot spread at the bar high and low**, relative to its 2.5-hour mean. These columns are
  named `funding_rate_*`, but they are not the exchange funding rate.
- **Sentiment and resistance scores.** For each bar, take the bars of the last 60 days (5m) or
  360 days (30m) with a similar delta, and see where this bar's price change falls in their
  distribution. "Sentiment" scores the price response to the delta. "Resistance" scores
  absorption: a large delta with little price movement. They are slow to compute, so they are
  cached on disk.
- **Categories** (`_discr`, 1-6) of delta strength.

The ML experiments used 92 of these values at each signal bar: 58 from 5m bars and 34 from 30m bars.

## Research and backtesting

**Signal.** The trigger is an anomalous perp bar at a local extreme, read as exhaustion:
- the bar is anomalous if its volume z-score is >= 2 and its normalised perp delta is >= 2 in the
  direction of the move, or if its volume z-score alone is >= 3;
- it is at a local extreme if it is in the top or bottom 10 % of the last 48 five-minute bars;
- a slightly weaker second anomaly that makes a new 48-bar extreme also counts.

The system trades against the move: aggressive buying at a high gives a short, aggressive selling at
a low gives a long. Exclusion filters then drop signals by feature thresholds: 58 threshold
conditions for longs and 74 for shorts.

**Backtest** (`research/algo_trading_dev_2.0.ipynb`). Bar by bar on BTCUSDT 5m data from 1 Sep 2021
to 11 Sep 2024 (318,552 bars). Entry at the signal bar's close. Exits are checked on perp highs and
lows, with the stop assumed first when a bar touches both stop and target. Taker fees are included.
Results are in R, the amount risked per trade.

| Trades | Ended at stop | Ended at target | Ended at time limit | Mean result |
|---:|---:|---:|---:|---:|
| 2,870 (1,857 long, 1,013 short) | 1,359 (47 %) | 1,011 (35 %) | 500 (17 %) | about +0.23R per trade |

**This result is in-sample.** The filter thresholds were found by searching the same trades the
backtest then scores, and the date-based train/test split in the notebook is commented out. The
+0.23R per trade is therefore an upper bound, not an expected result.

**ML trade filters.** Decision tree, random forest and XGBoost were trained to predict, at the
signal bar, whether a trade would hit its stop. They used a chronological 70/30 split and a grid
search. A filter helps only if the trades it lets through hit the stop less often than trades in
general. On the later 30 % of trades:
- decision tree and random forest: no lift. Among the trades they let through, the share of
  non-stop trades (0.39 and 0.41) was the same as in the whole test set (0.40);
- XGBoost: a small lift (0.50 against 0.45, about 1.7 standard errors). That is within noise, and
  it was not tested in R or on fresh data.

Overall, no edge was demonstrated. Feature importances were flat. Details, confusion matrices and
caveats: [`docs/research/backtest-and-ml-results.md`](docs/research/backtest-and-ml-results.md).

The features were also used for manual chart analysis; the method is summarised in
`docs/research/manual-analysis-method.md`. The hypotheses behind the features are in
`docs/research/hypotheses.md`.

## Live operation

`system/money_generation.py` ran on a Windows PC. At each 5-minute mark it:

1. fetches the closed bar;
2. updates the features for that row;
3. checks for a signal;
4. opens a trade for each configured account (only `client1` is active in the published copy):
   market entry, STOP_MARKET stop-loss, GTC LIMIT take-profit, all with deterministic client order
   IDs;
5. manages open trades (re-creates missing or expired orders, closes at the time limit, cancels
   unfilled entries);
6. writes the trade table to disk so a restart can resume.

It records an order-book snapshot every minute, rebuilds its data after a failed request, and
resyncs the Windows clock once an hour (at hh:30). It sets 100x leverage; the margin mode is not
recorded.

Indirect evidence that it ran with real orders in 2024:
- helper scripts with real order IDs for two accounts (Apr 2024);
- client order IDs in the robot's format (one most likely from Feb 2024; another from Jul 2023, from
  an earlier version);
- 4,616 one-minute order-book snapshots that only the live loop writes, recorded in daily
  sessions over 12-18 Jul 2024;
- a note from the end of Jun 2024 on restarting with a left-over trade-state file.

The live logs and trade files were not kept, so the number of live trades and their results are
unknown. See [`docs/live-operation-evidence.md`](docs/live-operation-evidence.md).

## Outcome

The system ran live with real orders in 2024. Live trading was not profitable (my statement; the
live trade records were not kept). The research did not establish an edge that holds up out of
sample, so I stopped.

## What I would do differently

1. **Walk-forward evaluation first.** The thresholds were tuned on the same data they were
   evaluated on. I would fix the evaluation before any tuning: choose thresholds on one period,
   score them on the next, and roll forward. I would also compare every model with a trivial
   baseline.
2. **Automated tests.** There were none. Sizing, stop and target prices, and the order state
   machine are pure functions or close to it, and they should have had unit tests before real
   money was involved.
3. **Streams instead of 5-minute polling.** All data came from REST polling every 5 minutes, and
   order books were snapshots. Exchange websocket streams would give trades, depth updates and
   order events as they happen, with no gaps between polls.
4. **Version control from day one.** The system was developed without git. This repository was
   assembled afterwards, so there is no history of how the code changed.
5. **Check liquidation distance against stop distance.** The live loop set 100x leverage, while
   the position size came from the risk per trade and stops were 0.4-1.8 % from entry. At 100x the
   margin posted is about 1 % of the position value. Depending on the margin mode, which is unknown,
   the liquidation price can therefore sit closer than the stop. I would compute the liquidation
   price for every order and refuse the trade unless it lies well beyond the stop.

### The next iteration (designed in Oct 2025, not built)

In Oct 2025 I wrote a charter and an architecture document for a rebuild that takes these lessons
in order. It was never built: the time went to other work. The plan had three phases, each with
its own acceptance check:

1. **Data infrastructure first.**
   - Asynchronous WebSocket streams for executed trades, incremental order-book updates and
     liquidations on spot and futures, with REST only for open interest.
   - One timeline across all sources, with a target timestamp alignment of under 100 ms.
   - Data-quality checks for gaps and inconsistent timestamps.
   - Time-series storage that can be replayed for backtests and ML. Parquet, HDF5, TimescaleDB
     and ClickHouse were to be compared on measured data volumes.
   - A dashboard for live and historical playback.
   - Acceptance: 24 hours of continuous operation without crashes, and dashboard updates under
     2 seconds.
2. **Strategy research on a backtesting framework** that replays the stored data. A strategy moves
   on only if it beats transaction costs in simulation.
3. **Execution last:** position and money management, logging and monitoring, paper trading
   before live trading, then a dedicated server for 24/7 operation.

The research focus was to move from signals on 5-minute bars to short-lived order-flow
imbalances: order-book depth imbalance, asymmetries in resting limit orders, liquidation patterns
and trade-flow anomalies, without holding a persistent directional position. The code was to be a
typed, tested Python package (pytest, Pyright, ruff), built with AI coding agents working from the
written charter and architecture.

## Repository layout

```
system/                       the live system, as last saved (flat imports; run with PYTHONPATH=system)
  money_generation.py         live loop - PLACES REAL ORDERS
  binance_API_func.py         ingestion, CSV store, logging, order-book snapshots, order execution
  calc_indicators.py          features, triggers, check_new_trade
  calc_indicators_new.py      identical copy of the trigger functions (imported, not called, in one ML cell)
  trade_features_func.py      stops, targets, fees, position size, trade record
  graphs_func.py              plot helpers for the chart notebooks
tools/                        one-off data and order scripts (several are for two accounts)
research/
  algo_trading_dev_2.0.ipynb  backtest, threshold mining, ML (images removed, text outputs kept)
  get_order_book_depth.ipynb  prototype of the order-book recorder
  graphs_30m_norm.ipynb       multi-panel indicator chart, BTCUSDT 30m (images removed)
  tradingview/signal_overlay.pine  TradingView script that marks signal times on a chart
data/sample/                  small public market-data samples (about 260 KB)
docs/
  architecture.md             data flow, modules, live-loop cycle, design decisions
  data-inventory.md           what the full local dataset contained
  live-operation-evidence.md  what shows live operation, and what was not kept
  research/                   hypotheses, manual-analysis method, robot notes, backtest/ML results
requirements.txt              unpinned dependencies
```

## How to run

The code was written for one Windows machine and never packaged. These steps run the pieces;
they do not make it a product.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # unpinned: versions used in 2023-2024 were not recorded

# API keys are read only from environment variables (account 1: bk_1 / bs_1, account 2: bk_2 / bs_2).
export bk_1="<your Binance API key>"
export bs_1="<your Binance API secret>"

# Run from the repository root: the code writes hist_data/ and trades_info/ relative to the
# working directory (both are git-ignored). Use an absolute PYTHONPATH so it also works in research/.
export PYTHONPATH="$PWD/system"

# Build some BTCUSDT 5m history (the pattern used in tools/calc_altcoins.py).
python -c "import os; from binance.client import Client; import binance_API_func as b; \
c = Client(os.environ['bk_1'], os.environ['bs_1']); b.log_initialize('BTCUSDT'); \
b.update_klines_and_OI(c, 'BTCUSDT', '5m', start_time_reserve='2024-01-01 00:00:00')"

python tools/get_sumOpenInterest_last_30days.py   # 30 days of 5m open interest for 20 perpetuals

# Notebooks open with their own folder as the working directory and read hist_data/ from there.
ln -s ../hist_data research/hist_data
jupyter lab
```

These commands were written for this publication from the code; they were not re-run against the
exchange.

> **Warning: `system/money_generation.py` places real orders** on the Binance futures account
> behind `bk_1` / `bs_1`. It sets 100x leverage on BTCUSDT and sizes each trade from
> `usdt_per_trade_clients`, which is a placeholder in this copy. It also expects 400 days of 30m and
> 80 days of 5m history in `hist_data/BTCUSDT/` (it raises an error when there is none), and it
> calls Windows time-service commands once an hour. Do not run it unless you mean to trade.

Known issues are listed at the end of `docs/architecture.md`.

## About this publication

- **Code.** Written in 2023-2024 and published as last saved on the development machine. One
  module, `system/binance_API_func.py`, was edited in Mar 2025. Its differences from a Jul 2024
  snapshot are listed in `docs/architecture.md`. The only other changes are:
  - the sanitisation listed below;
  - line endings converted from CRLF to LF;
  - the files of the original flat folder grouped into `system/`, `tools/` and `research/`;
  - the TradingView script renamed from its original Russian file name to
    `research/tradingview/signal_overlay.pine`.

  No logic was changed and no commented-out code was removed.
- **Comments** are partly in Russian, as written. Some log and error messages are in Russian too.
- **Docs and assembly.** The README and everything in `docs/` were written in Dec 2026 with AI
  assistance, from the original files. The following were also done in Dec 2026 with AI assistance:
  - the selection of files;
  - the sanitisation;
  - the edits to notebook outputs;
  - `requirements.txt` and `.gitignore`;
  - the cutting of the data samples.

  The files in `docs/research/` are English summaries or translations of the original Russian
  notes, with personal remarks left out.
- **History.** This repository was first published in Mar 2025 as `binance_utils`, a cleaned
  extract with English docstrings added and Russian comments removed. That extract and its 2025
  README are the first two commits and remain in the git history. This README supersedes the 2025
  one. The plotting code had been published separately in Mar 2025 as `trading_indicators_dashboard`,
  a separate repository that is being made private. That code is included here as the 2024 original
  `system/graphs_func.py`, and part of its data is in `data/sample/`.
- **Not included, and why:**
  - early scripts and notebooks (`old scripts/`, Jun 2023 - Mar 2024), because some contain
    hard-coded API keys;
  - scratch `test*.py` scripts, which call the live API with no assertions and are not tests;
  - unrelated experiments (`test_ML/`, `DSP_examples.ipynb`);
  - an account-balance script;
  - an earlier run of the research notebook (`algo_trading_dev.ipynb`: same workflow, 488 trades,
    Jan 2023 - Sep 2024);
  - five more chart notebooks with the same code and different settings;
  - a trivial depth-fetch notebook and a one-off download script;
  - the March 2025 extract files kept in `test/`;
  - the full dataset, logs, the (empty) trade-state folder, CSV/JSON dumps and bytecode caches;
  - the manual trade journal (May-Jun 2024);
  - the other Word and Excel research files (the idea documents, the manual-analysis document and
    the robot note are summarised or translated in `docs/research/` instead);
  - a position-size calculator and a Pine template spreadsheet;
  - a list of third-party learning videos;
  - all images.

### Sanitisation

Only the items below were changed. They are recorded by kind and file; the original values are
not reproduced anywhere.

| Kind of value | Files | Replacement |
|---|---|---|
| Environment-variable names that contained a person's name (second account, commented-out line) | `system/money_generation.py` | `bk_2` / `bs_2` |
| Risk amount per trade in USDT, active and commented-out lines (reveals account size) | `system/money_generation.py` | `10.0`, marked `PLACEHOLDER (sanitised)` |
| Risk amount per trade in USDT | `tools/open_orders.py` | `10`, marked `PLACEHOLDER (sanitised)` |
| Position sizes / order size | `tools/close_order.py`, `tools/change_order.py` | small values marked `PLACEHOLDER (sanitised)` |
| Exchange order IDs (active and commented-out) | `tools/update_orders_info.py`, `tools/cancel_open_orders.py`, `tools/change_order.py` | `'<ORDER_ID>'` |
| A robot client order ID containing an order date and time (commented-out line) | `tools/executed_orders_info.py` | `'short_<Mon>_<DD>_<HH>_<MM>_<SS>'` |
| A person's name in a comment describing the second account | `tools/cancel_open_orders.py`, `tools/close_order.py`, `tools/update_orders_info.py` | `client_2` |
| Notebook output: Windows user-profile path (contains the user name) in a warning | `research/algo_trading_dev_2.0.ipynb` | `<ipykernel temp file>` |
| Notebook output: absolute project path (drive letter and folders), 5 occurrences | `research/algo_trading_dev_2.0.ipynb` | file name only |
| Notebook output: Python installation path in an error traceback, 8 occurrences | `research/algo_trading_dev_2.0.ipynb` | `<site-packages>` |
| Notebook image outputs (charts, confusion matrices): 12 and 1 | `research/algo_trading_dev_2.0.ipynb`, `research/graphs_30m_norm.ipynb` | removed |
| Research notes (idea documents, manual-analysis document) | `docs/research/hypotheses.md`, `docs/research/manual-analysis-method.md` | English summaries of the original Russian notes, with personal remarks left out |

Left unchanged on purpose:
- price levels in the tools (for example a stop price and a limit price), which are public market
  prices;
- `USD_PER_TRADE = 100` in the research notebook and the simulated results that depend on it,
  because it is the simulation unit (1R = 100), not an account amount;
- environment-variable names `bk_1` / `bs_1` / `bk_2` / `bs_2`, which hold no values.

## License

MIT, see `LICENSE`.
