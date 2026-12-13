# Data inventory

The system kept all its data in a local folder, `hist_data/`. That folder is **not** published
because it is about 680 MB (647 MiB). The numbers below were computed in Dec 2026 over the original folder,
with small Python scripts that use only the standard library (no pandas). Row counts exclude header
lines. Dates are the UTC bar timestamps inside the files. Small samples are in `data/sample/`
(see the end of this document).

## Totals

| Item | Value |
|---|---|
| Total size of `hist_data/` | 678,721,198 bytes (about 680 MB, 647 MiB) |
| Symbol folders | 40 (39 with data; one holds only a log and an empty folder) |
| Kline files | 226 files, 1,809,698 rows, 38 symbols, 51 symbol x interval series |
| Open-interest files | 514 files, 3,201,294 distinct rows (symbol x timestamp), 23 symbols. The files hold 3,839,575 rows in total, because chunks overlap. |
| Feature cache files (`delta_price_indicators_*.csv`) | 38 files, 1,428,461 rows, 25 symbols |
| Order-book files | 63 files (9 types x 7 days), 502,374 rows, BTCUSDT only, 28 MB |
| Ingestion log files | 40 files (one per symbol folder), 128,980,989 bytes |

Kline rows within one series do not overlap: each chunk starts after the previous one ends.

## File formats

All files are CSV with a `;` separator. The index column `time_UTC` holds the bar **close** time in UTC.

| File | Columns |
|---|---|
| `klines_<SYM>_<int>_<dd.mm.yyyy>-<dd.mm.yyyy>.csv` | `time_UTC; open; high; low; close; volume; number_of_trades; taker_buy_vol` for spot, then the same seven columns with suffix `_d` for the USDT-M perpetual (15 columns). Nine files have only the 8 spot columns. These are pairs with no perpetual or with a BTC quote: ATOMBTC, ETHBTC, BONKUSDT, FLOKIUSDT, PEPEUSDT, QIUSDT, SHIBUSDT. |
| `sumOpenInterest_<SYM>_5m_<from>-<to>.csv` | `time_UTC; sumOpenInterest` |
| `delta_price_indicators_<int>.csv` | `time_UTC`, six sentiment / resistance columns (spot and perp), eight `_discr` category columns (15 columns) |
| `aggr_orderbook_{spot,perp}_{bids,asks}_<dd.mm.yyyy>.csv` | `price; quantity; time_UTC`. Depth summed in 25 USDT price bins, trimmed to 5 % from the best price. |
| `step_sums_orderbook_{spot,perp}_{bids,asks}_<dd.mm.yyyy>.csv` | `step_pct_from_bid0` (or `_ask0`); `bid0; bid1` (or `ask0; ask1`); `sum_qty; time_UTC`. Depth summed in 0.1 % (spot) or 0.05 % (perp) steps from the best price. |
| `orderbook_timeinfo_<dd.mm.yyyy>.csv` | `time_UTC; client_time_before_request; client_time_after_request; server_time_after_request; last_update_id_spot; last_update_id_perp; E_perp; T_perp` |

A new kline chunk is written only when at least 10 days of new bars have arrived, and a new
open-interest chunk only after 5 days. Shorter updates are used in memory and fetched again next
time. See `update_klines_and_OI` in `system/binance_API_func.py`.

## BTCUSDT (the traded symbol)

| Series | Files | Rows | First bar | Last bar |
|---|---:|---:|---|---|
| Klines 5m (spot + perp) | 7 | 345,048 | 2021-06-01 | 2024-09-11 01:55 |
| Klines 30m (spot + perp) | 27 | 95,327 | 2019-10-01 | 2025-03-08 23:00 |
| Open interest 5m | 56 | 332,929 | 2023-03-31 | 2025-06-21 |
| Feature cache 5m | 1 | 323,447 | 2021-08-15 | 2024-09-11 |
| Feature cache 5m, backup folder `since_01.01.2023` | 2 | 426,680 | 2021-08-15 | 2024-06-10 |
| Feature cache 30m | 1 | 76,625 | 2020-10-25 | 2025-03-09 |

The 5m kline files were written on 21 Jun, 1 Jul, 12 Jul, 22 Jul, 5 Aug and 11 Sep 2024 (dates in
the file names). This fits regular updates during that period, but it does not prove the live loop
was running: the notebooks call the same update function.

## Other symbols

Kline series per symbol (5m and/or 30m, with the date range of the bars):

| Symbol | Klines | Open interest 5m |
|---|---|---|
| ETHUSDT | 5m 2023-10-15..2024-06-01; 30m 2022-07-01..2024-11-18 | 2023-06-16..2025-06-21 |
| SOLUSDT, NEARUSDT, ATOMUSDT, XRPUSDT, AAVEUSDT | 5m from 2023-10-15, to Apr-May 2024; 30m from 2022-07-01, to Apr-Jun 2024 | from Jan 2024 to 2025-06-21 |
| ADAUSDT, AVAXUSDT, DOGEUSDT, DOTUSDT | 5m, between 2023-10 and 2024-06; 30m from 2022-07 (DOTUSDT 2022-12) to May-Jun 2024 | from Jan 2024 (DOTUSDT Apr 2024) to 2025-06-21 |
| BNBUSDT, LINKUSDT, DYDXUSDT, ENSUSDT, IMXUSDT, APTUSDT | 30m from 2022-07 (APTUSDT 2022-11) to between Feb and Jun 2024 | from Jan 2024 to 2025-06-21 |
| TIAUSDT, MANTAUSDT | 30m: TIAUSDT 2023-11..2024-06, MANTAUSDT 2024-01..2024-03 | from Jan 2024 to 2025-06-21 |
| ARBUSDT | none | 2024-01-09..2025-06-21 |
| GRTUSDT, MATICUSDT, MEMEUSDT | 30m (MEMEUSDT also 5m) | short series in 2024 |
| AGIXUSDT, GLMUSDT, LTCUSDT, MINAUSDT, NOTUSDT, ROSEUSDT, SUIUSDT, WLDUSDT, JUPUSDT | 30m and/or 5m, 2022-2024 | none |
| ATOMBTC, ETHBTC, BONKUSDT, FLOKIUSDT, PEPEUSDT, QIUSDT, SHIBUSDT | 30m, spot only | none |

Open interest for 20 perpetuals was refreshed with `tools/get_sumOpenInterest_last_30days.py`.
Binance serves only about the last 30 days of this history, so it had to be fetched regularly. Most
series run to 21 Jun 2025, after active development had stopped.

## Order-book snapshots

Written by `save_orderbook_to_csv`, called once a minute from the live loop
(`system/money_generation.py`). BTCUSDT spot (5,000 levels requested) and perpetual (1,000 levels).

| Item | Value |
|---|---|
| Snapshots | 4,616 one-minute snapshots, 2024-07-12 01:47 to 2024-07-18 06:06 UTC |
| Coverage of that span | 52 % of minutes |
| Sessions | Six sessions of 11.4-13.0 hours that start between 00:02 and 02:34 UTC (12-17 Jul), then two short ones (2.8 h and 1.3 h) on 17-18 Jul. In total about 77 hours. |
| Snapshots per day (UTC) | 692, 686, 707, 749, 757, 825, 200 (12-18 Jul) |
| Request time (client clock, both depth requests plus a server-time request) | median 1.25 s, 95th percentile 2.68 s, maximum 44.5 s |
| Server time minus client time after the requests | median -0.025 s, 5th percentile -0.39 s, 95th percentile +0.24 s, range -5.55 s to +1.28 s |

A separate spreadsheet in the original folder compares 127 backtest signals with bid/ask
imbalance figures from a third-party order-flow tool. It is not published.

## Ingestion logs

Each symbol folder has one log, written by the download and feature code when it runs from the
notebooks and tools. The live loop writes its own logs elsewhere (`trades_info/algo_trading/`). That
folder is empty in the archive (see `docs/live-operation-evidence.md`). Log timestamps are local
machine time, not UTC.

| Item | Value |
|---|---|
| Records | 342,188 (342,077 INFO, 111 ERROR) |
| Days with records | 201 distinct days, 19 Feb 2024 to 22 Jun 2025 |
| Records per month | Feb 2024: 31,477; Mar: 89,375; Apr: 77,230; May: 61,902; Jun: 37,326; Jul: 7,878; Aug: 4,381; Sep: 3,358; then about 2,500-5,000 per month until Jun 2025 |

On 23 Jun 2024 the BTCUSDT log has 9,887 entries from the incremental (`last_row`) feature path. The
log does not record why that path was run outside the live loop on that day.

## Samples in `data/sample/`

All samples are public market data cut from the files above. Nothing in them relates to an account.

| File | Content | Size |
|---|---|---:|
| `klines_BTCUSDT_5m_2024-07-15.csv` | 288 bars of BTCUSDT 5m spot + perp klines, 2024-07-15 00:05 to 2024-07-16 00:00 UTC (one UTC day, close-time stamps). Cut from `klines_BTCUSDT_5m_12.07.2024-22.07.2024.csv`. | 41 KB |
| `sumOpenInterest_BTCUSDT_5m_2024-07-15.csv` | 288 rows of 5m open interest, same day | 10 KB |
| `orderbook_snapshot_2024-07-15_1200UTC/` | One order-book snapshot written by the live loop at 2024-07-15 12:00 UTC: all nine file types, rows of that minute only | 6 KB |
| `indicators_BTCUSDT_30m_2025-03-05_to_2025-03-08.csv` | The last 144 rows (3 days) of a 30m BTCUSDT feature table with 93 columns, produced by `calc_all_indicators` in Mar 2025. The full 2,161-row table was published in the earlier `trading_indicators_dashboard` repository. **This file uses a comma separator**, unlike the rest of the store. `CVD` columns are cumulative from the start of the loaded history, so their absolute level has no meaning in a sample. | 201 KB |

The samples were cut with a short standard-library script: rows were selected by timestamp, with no
other changes apart from Unix line endings.
