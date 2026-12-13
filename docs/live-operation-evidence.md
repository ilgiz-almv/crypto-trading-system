# Live operation: evidence and gaps

The system placed real orders on Binance USDT-M futures in 2024. This document lists what supports
that statement, how strong each item is, and what was not kept. It contains no account data,
balances or amounts.

## What the evidence shows

| # | Evidence | Where | What it shows | Limits |
|---|---|---|---|---|
| 1 | The live loop creates authenticated clients from environment variables, sets leverage, reads the USDT balance, sends entry, stop-loss and take-profit orders, and persists open trades to `actual_trades_client_N.csv` | `system/money_generation.py`, `system/binance_API_func.py` | The code was written to trade with real money, not on a paper or testnet endpoint: no testnet flag is set | Code alone does not show that it ran |
| 2 | 4,616 one-minute order-book snapshots, 12-18 Jul 2024, in `hist_data/BTCUSDT/orderbook_depth_aggr/` | One snapshot in `data/sample/orderbook_snapshot_2024-07-15_1200UTC/`; statistics in `docs/data-inventory.md` | The only code in the archive that writes to this folder is the live loop. The prototype notebook (`research/get_order_book_depth.ipynb`) writes to a different folder, `test_order_book/`. So the live loop ran in daily sessions of about 11-13 hours for six days, about 77 hours in total. | Running the loop does not by itself mean that orders were sent. Orders go out only when a trigger fires. |
| 3 | Helper scripts with exchange order IDs hard-coded for two accounts ("my account" and "my sub-account"), and a script that closes positions by market for both accounts | `tools/update_orders_info.py`, `tools/cancel_open_orders.py`, `tools/close_order.py` (all last saved 18 Apr 2024) | Real orders existed on two accounts in Apr 2024, and they were managed by script | The IDs were replaced with placeholders before publication. The scripts do not show whether the robot or a person placed those orders. |
| 4 | Client order IDs in the robot's own format (`<direction>_<Mon>_<DD>_<HH>_<MM>_<SS>`, plus `_stop`) hard-coded in helper scripts: one from July, in a script last saved in Jan 2024 (so July 2023), and one from February, in unpublished scratch scripts (most likely Feb 2024) | `tools/executed_orders_info.py` (placeholder); the scratch scripts are not published | Orders were sent with the robot's ID scheme. This format matches the 2023 code; the final 2024 code uses `<DD>_<Mon>`. | The July ID points to an earlier version of the robot, in 2023. The IDs were replaced with placeholders. |
| 5 | A note written at the end of Jun 2024 about restarting the robot when a left-over `actual_trades` file exists | `docs/research/robot-improvement-notes.md` | The restart and crash-recovery path was used in practice | It is a note, not a log |
| 6 | Bytecode caches from Aug 2023 contain order lookup by client order ID and the `limit_id` / `stop_id` / `tp_id` fields | Original machine only (caches are not published) | Order-handling code already existed in Aug 2023 | Not published |

## What was not kept

- **Live loop logs and trade files.** The live loop writes its logs, `actual_trades_client_N.csv`
  and `closed_trades_client_N.csv` to `trades_info/algo_trading/`. In the archive this folder is
  empty. So the number of live trades, their dates, their results and the total live P&L are
  **unknown**, and no figure for them is given anywhere in this repository.
- **How long it ran.** The only time-stamped trace of the loop running is the 12-18 Jul 2024
  order-book data. The data files and ingestion logs show regular data updates until Sep 2024. They
  are written by code that the notebooks also call, so they cannot be attributed to the live loop.
- **Exchange statements.** Account statements were not used for this publication. They would
  reveal account size.
- **Margin mode.** The live loop sets 100x leverage. Whether the account used cross or isolated
  margin is not set in code and not recorded.

## Outcome (owner's statement)

The owner's account is that live trading did not make money and that he stopped because the research
did not show an edge that would hold up out of sample. There are no trade records to confirm or
contradict the first part. The research results behind the second part are in
`docs/research/backtest-and-ml-results.md`.
