from binance.client import Client
import os
from binance_API_func import get_sumOpenInterest, log_initialize
import time

api_key = os.environ.get('bk_1')
api_secret = os.environ.get('bs_1')
client = Client(api_key, api_secret)
interval_str = "5m"
ticker_list = [
    'BTC', 'ETH', 'BNB', 'SOL', 'XRP', 'ADA', 'AVAX', 'DOGE',
    'LINK', 'ATOM', 'IMX', 'TIA', 'ARB', 'APT', 'ENS', 'NEAR',
    'MANTA', 'DYDX', 'AAVE', 'DOT'
]

for ticker in ticker_list:
    symbol = ticker + "USDT"
    path = f"hist_data/{symbol}"

    log_initialize(symbol, path)

    df = get_sumOpenInterest(client, symbol, interval_str)

    start_date = df.index[0].strftime("%d.%m.%Y")
    end_date = df.index[-1].strftime("%d.%m.%Y")

    filename = f"{path}/sumOpenInterest/sumOpenInterest_{symbol}_{interval_str}_{start_date}-{end_date}.csv"
    df.to_csv(filename, sep=';', index=True)

    time.sleep(1)
