# Robot improvement notes (end of Jun 2024)

English translation of a short Russian note, `Доработка робота.docx` ("Improving the robot"), written
on 29-30 Jun 2024. Item 2 refers to restarting the live loop. The note is not published. The note is translated in full.

1. Perhaps check the current price before opening a trade, so the stop is calculated correctly.
   More precisely: the stop is already fixed, but the position size can be refined.
2. If the `actual_trades` file was not deleted, first check how much time has passed.
3. Try a strategy that, after a signal, places a limit order some percentage above or below the
   price, and increases the take-profit by reducing the stop?

Context in the code:
- Item 1: `create_new_trade` (`system/trade_features_func.py`) sizes the trade from the close of the
  signal bar, while the entry is sent as a market order some seconds later.
- Item 2: `system/money_generation.py` reloads `trades_info/algo_trading/actual_trades_client_N.csv`
  at start-up and continues managing those trades. It does not check how old the file is.
- Item 3: `open_orders` has a commented-out `LIMIT` entry next to the `MARKET` entry that is used.
