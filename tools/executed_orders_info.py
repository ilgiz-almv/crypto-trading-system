from binance.client import Client
import os
import logging
import pandas as pd
from tabulate import tabulate



# # Save last trades into log file ------------------
# trades_num = 200
# trades = client.futures_account_trades(symbol='BTCUSDT', limit=trades_num)
# logging.info(
#     f"\nLast BTCUSDT {trades_num} trades in binance futures account:\n\n"
#     f"{tabulate(trades, headers='keys', tablefmt='pipe')}\n"
# )
# # -------------------------------------------------

# limit_info = client.futures_get_order(symbol=symbol, origClientOrderId='short_<Mon>_<DD>_<HH>_<MM>_<SS>')  # PLACEHOLDER (sanitised)
# pprint(limit_info)
