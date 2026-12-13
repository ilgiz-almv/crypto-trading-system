# Architecture

This document describes the system as it is in `system/` and `tools/`. Function names refer to the
published code. Everything here can be checked against the source files.

## Data flow

```
Binance REST API (python-binance Client), polled; no websockets
  - spot and USDT-M perpetual klines, 5m and 30m: OHLCV, trade count, taker-buy volume
  - open-interest history, 5m (the exchange serves only the last ~30 days)
  - order-book depth: spot limit 5000, perp limit 1000
  - futures account and order endpoints
        |
        v
INGESTION  binance_API_func.py
  get_klines_data / get_sumOpenInterest / get_data_last_raw / update_klines_and_OI
  - retries on every request
  - bars re-stamped at close time (open time + interval)
  - gap check against the expected time grid, then reindex and interpolate
  - NaN / zero checks, rounding to the precision seen in the data
  - one log file per symbol
        |
        v
STORAGE  CSV files, ';' separator, UTC index 'time_UTC'
  hist_data/<SYMBOL>/<interval>/klines_<SYMBOL>_<interval>_<from>-<to>.csv   (chunk written when >= 10 new days)
  hist_data/<SYMBOL>/sumOpenInterest/sumOpenInterest_<SYMBOL>_5m_<from>-<to>.csv  (chunk when >= 5 new days)
  hist_data/<SYMBOL>/<interval>/delta_price_indicators_<interval>.csv        (cache of slow features)
  hist_data/BTCUSDT/orderbook_depth_aggr/*.csv                                 (one file per type per day)
        |
        v
FEATURES  calc_indicators.py  (one module for research and live; live updates use *_last_row)
  calc_all_indicators           batch mode, whole history
  calc_all_indicators_last_row  incremental mode, last bar only
        |
        +------------------------------+
        v                              v
SIGNALS  trigger_long_calc /        CHARTS  graphs_func.py + chart notebooks
         trigger_short_calc         (multi-panel matplotlib figures used for manual analysis)
         check_new_trade
        |
        v
RISK AND SIZING  trade_features_func.py
  stop = ATR x 4.5 (long) / 5.5 (short), clamped to 0.4-1.8 % of price
  take-profit = 2 x stop; time limit 25 h (long) / 30 h (short)
  size = risk amount / stop distance, reduced until stop loss + taker fees <= risk amount
        |
        v
EXECUTION AND STATE  binance_API_func.py
  open_orders / update_orders_info / cancel_orders / close_orders
  entry (MARKET), stop-loss (STOP_MARKET), take-profit (LIMIT, GTC)
  per-order status: not_created / NEW / PARTIALLY_FILLED / FILLED / CANCELED / EXPIRED (+ CLOSED for the trade)
        ^
        |
LIVE LOOP  money_generation.py
  wakes on 5-minute boundaries, 30-minute sub-cycle at minutes 0 and 30,
  order-book snapshot every minute, reconnect mode, trade state persisted to CSV

RESEARCH LOOP  research/algo_trading_dev_2.0.ipynb
  backtest -> label each trade (stop-loss or not) -> threshold search / ML -> thresholds
  copied back into the trigger functions
```

## Modules

Line counts are for the published files. Dates are the last-modified dates of the original files on
the development machine.

| File | Lines | Last modified | Role |
|---|---:|---|---|
| `system/money_generation.py` | 472 | 2024-07-17 | Live loop. Places real orders. |
| `system/binance_API_func.py` | 1,536 | 2025-03-14 (see note below) | Ingestion, gap checks, CSV store, logging, order-book snapshots, order execution |
| `system/calc_indicators.py` | 1,458 | 2024-07-14 | Features (batch and incremental), triggers, `check_new_trade` |
| `system/calc_indicators_new.py` | 291 | 2024-07-06 | The two trigger functions only, identical to those in `calc_indicators.py`. The backtest imports the triggers from `calc_indicators.py`; one ML cell of the research notebook imports this module but does not call it. |
| `system/trade_features_func.py` | 191 | 2024-07-17 | Stop, take-profit, fees, position size, new-trade record |
| `system/graphs_func.py` | 249 | 2024-06-24 | Plot helpers for the chart notebooks |
| `tools/get_klines.py` | 27 | 2024-02-12 | One-off kline download for one symbol |
| `tools/get_sumOpenInterest_last_30days.py` | 30 | 2024-09-19 | Refreshes 5m open interest for 20 perpetuals |
| `tools/calc_altcoins.py` | 54 | 2024-02-20 | Updates data and features for five altcoins |
| `tools/time_resync.py` | 12 | 2024-06-29 | Windows clock resync (needs admin rights) |
| `tools/orders_func.py` | 341 | 2024-03-14 | Earlier manual order module (opens a client and a log file on import) |
| `tools/open_orders.py` | 175 | 2024-06-08 | Manual order entry with stop and take-profit |
| `tools/change_order.py` | 12 | 2024-02-13 | Replaces one open order |
| `tools/close_order.py` | 33 | 2024-04-18 | Closes positions by market for two accounts |
| `tools/cancel_open_orders.py` | 20 | 2024-04-18 | Cancels open orders for two accounts |
| `tools/update_orders_info.py` | 19 | 2024-04-18 | Queries order status for two accounts |
| `tools/executed_orders_info.py` | 19 | 2024-01-30 | Commented-out queries of filled orders |

The system modules total 4,197 lines and the tools 742 lines.

The original was one flat folder, so modules import each other by bare name (`import binance_API_func as bapi`).
Run everything with `PYTHONPATH=system` (see the README).

### Note on `binance_API_func.py`

This file was last saved on 14 Mar 2025, while the earlier public extract was being prepared. A Python
bytecode cache of the same module from 14 Jul 2024 survived on the machine. Comparing the names and
constants of each function in that cache with the published source shows four differences:

1. `close_orders` rounds the close quantity with `tff.PERP_AMOUNT_PRECISION`. The Jul 2024 version
   used `tff.num_to_str` with `tff.AMOUNT_PRECISION`. That name no longer exists in the
   `trade_features_func.py` of 17 Jul 2024, so the change fixes a broken reference.
2. `open_orders` gained one `float(...)` conversion.
3. `get_sumOpenInterest` requests a 29-day window instead of 28 days.
4. A docstring in `save_orderbook_to_csv` notes a known edge case in the depth trimming.

Every function starts on the same line in both versions. This comparison cannot detect changes that
use only names and constants already present in a function. When these edits were made between
Jul 2024 and Mar 2025 is not known.

## The live loop, cycle by cycle

`system/money_generation.py`, BTCUSDT only:

1. **Start-up.** Creates one `Client` per account from environment variables, sets leverage to 100x,
   logs the USDT balance, and loads any `trades_info/algo_trading/actual_trades_client_N.csv` left by a
   previous run. This is the crash-recovery path.
2. **Full refresh (first cycle, and after any data failure).** `update_klines_and_OI` reads the CSV
   store, downloads the missing bars, and keeps the last 80 days of 5m bars and 400 days of 30m bars.
   `calc_all_indicators` then computes all features. The last 30m feature values are copied onto
   the last 5m row.
3. **Between 5-minute marks.** Sleeps to each minute boundary and saves an order-book snapshot
   (`save_orderbook_to_csv`: spot and perp depth, aggregated in 25 USDT price bins, plus sums in
   0.1 % (spot) and 0.05 % (perp) steps, trimmed to 5 % from the best price).
4. **At each 5-minute mark.** `get_data_last_raw` fetches the bar that just closed.
   `calc_all_indicators_last_row` updates the features for that row only. At minutes 0 and 30 the
   same is done for the 30m frame.
5. **Signal.** `check_new_trade` returns `long`, `short` or `None`. On a signal, each account
   with 25 or fewer open trades gets a new trade record (`create_new_trade`), and `open_orders` sends the
   entry, the stop-loss and the take-profit. The loop supports several accounts, but only one
   (`client1`) is active in the published copy.
6. **Trade management.** Each open trade is refreshed with `update_orders_info`, then:
   - entry filled but stop or take-profit missing: create them again;
   - stop or take-profit filled: cancel the other order and mark the trade `CLOSED`;
   - take-profit `EXPIRED` while the stop is live: create it again with the same client order ID;
   - time limit reached: close by market (`close_orders`);
   - entry not filled within 15 minutes: cancel.
7. **Persistence.** Closed and cancelled trades are appended to `closed_trades_client_N.csv`. Open
   trades are written to `actual_trades_client_N.csv`, which is deleted when no trades are open.
8. **Clock.** Once an hour, in the cycle at hh:30, the loop runs the Windows time-service resync.

Every step is written to a timestamped log file under `trades_info/algo_trading/`. The log includes
the full last feature row, in tables of 25 columns.

## Design decisions

- **Bars stamped at close time.** Binance stamps a kline with its open time. The ingestion code
  shifts it to the close time. A 5m row at 10:30 and a 30m row at 10:30 then describe the same
  finished interval, so joining timeframes does not use a bar before it has closed.
- **Gap checks before use.** `check_and_fill_time_steps` rebuilds the expected time grid, logs the
  share of missing timestamps and lists them. Above a threshold (5 % by default) it logs an error.
  It does not reject the data. `data_preparation` counts NaN and zero values per column, and
  treats rows with either as missing. The missing rows are then filled by linear interpolation and
  rounded to the precision seen in the data.
- **Incremental store.** New bars are appended in date-named chunk files and duplicates are dropped
  on load. Open interest has its own chunks because the exchange keeps only about 30 days of it, so
  it had to be refreshed regularly to build a history.
- **Cache for slow features.** The sentiment and resistance features need a window of up to
  360 days for every bar. They are stored in `delta_price_indicators_<interval>.csv` and only new
  rows are computed.
- **One feature module for research and live.** The notebooks call the same
  `calc_all_indicators` that the live loop uses for its full refresh. After the first cycle the live
  loop switches to separate functions (`calc_all_indicators_last_row` and the other `*_last_row`
  functions) that compute only the newest row, so it does not recompute 80 days of features every
  5 minutes. These are separate implementations of the same calculations, not the same code.
- **Persisted trade state.** Each trade is one row with the IDs, prices, quantities and status
  of its three orders. Because this table is written to disk every cycle, a restart picks up open
  trades. A note from the end of Jun 2024 (`docs/research/robot-improvement-notes.md`) proposes
  checking how old a left-over state file is. The code does not do that.
- **Deterministic client order IDs.** `<direction>_<DD>_<Mon>_<HH>_<MM>_<SS>`, with `_stop` and
  `_tp` suffixes. An order can always be found again from the trade record, even after a restart.
- **Reconnect mode.** If a request fails after its retries, the loop sets `connection_problem`,
  waits for the next 5-minute mark and rebuilds the frames from the store. It does not continue
  with a frame that has a gap.
- **Time.** Binance rejects signed requests whose timestamp is too far from server time, so the
  loop resyncs the Windows clock once an hour (at hh:30). Each order-book snapshot records the client time
  before and after the request and the server time, so latency and clock offset can be measured
  later (see `docs/data-inventory.md`).

## Behaviour worth knowing before reading the code

These are facts about the published code. It has not been changed.

- The entry order in `open_orders` is called "limit", but it is sent as a `MARKET` order. The `LIMIT`
  version is commented out above it.
- Orders pass `positionSide` (`LONG` / `SHORT`). Binance accepts this only in hedge (dual-side)
  position mode.
- Retries mostly have no pause, and nothing uses an increasing back-off:
  - order requests are retried up to 5 times immediately;
  - kline and open-interest downloads retry immediately;
  - `get_data_last_raw` sleeps 1 s only when the newest bar is not closed yet, and retries
    immediately after an error;
  - the order-book fetch sleeps 0.5 s after an error.
- The live loop sets 100x leverage, while position size comes from the risk amount and the stop
  distance. The code does not compare the liquidation price with the stop price. The margin mode
  (cross or isolated) is not set in code and is not recorded anywhere.
- `tools/open_orders.py` calls an older `amount_per_trade` signature and does not run with the
  final `trade_features_func.py`. `tools/get_klines.py` passes the arguments of `log_initialize` in
  the wrong order. `tools/executed_orders_info.py` is entirely commented out.
- Several helpers write to folders relative to the working directory (`hist_data/`,
  `trades_info/`).
- Comments and some log and error messages are in Russian.
