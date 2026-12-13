from binance.client import Client
import pandas as pd
from binance_API_func import get_klines_data, log_initialize
import os

symbol = 'JUPUSDT'
interval_str = "5m"
path = f"hist_data/{symbol}"
end_time = None
df = pd.DataFrame()

api_key = os.environ.get('bk_1')
api_secret = os.environ.get('bs_1')
client = Client(api_key, api_secret)

log_initialize(path, symbol)

start_time = "31.01.2024 16:05:00"
# end_time = "10.01.2024 00:00:00"

df = get_klines_data(client, symbol, interval_str, start_time, end_time)

start_date = df.index[0].strftime("%d.%m.%Y")
end_date = df.index[-1].strftime("%d.%m.%Y")

filename = f"{path}/{interval_str}/klines_{symbol}_{interval_str}_{start_date}-{end_date}.csv"
df.to_csv(filename, sep=';', index=True)
