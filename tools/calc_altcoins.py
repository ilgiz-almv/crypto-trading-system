import numpy as np
import pandas as pd
import os
from binance.client import Client
from binance_API_func import update_klines_and_OI, log_initialize, convert_to_msec
from calc_indicators import calc_main_indicators, calc_delta_price_indicators


api_key = os.environ.get('bk_1')
api_secret = os.environ.get('bs_1')
client = Client(api_key, api_secret)
interval_str = "5m"
ticker_list = ['ETH', 'ATOM', 'XRP', 'SOL', 'NEAR']

for ticker in ticker_list:
    symbol = ticker + "USDT"
    filename_delta_price = f"hist_data/{symbol}/{interval_str}/delta_price_indicators_{interval_str}.csv"
    start_time_reserve = "2023-10-15 00:00:00"
    is_OI_included = False

    NORMALIZATION_PERIOD_H = 360  # 15 days
    LIQUIDATION_DETECT_PERIOD_H = None  # 2.5 hours for 5m interval
    DELTA_ROL_SUM_PERIODS_H = [2, 6]  # hours for delta rolling sum calc for 5m interval
    DEL_PRICE_ROL_SUM_PERIODS_H = DELTA_ROL_SUM_PERIODS_H + [12, 24, 48]
    WINDOW_FOR_DELTA_PRICE_DISTR_H = 1440  # 60 days for 5m interval
    EMA_LENGTH_H = [1, 2, 3, 4]
    TIME_STEP_SEC = int(convert_to_msec(interval_str) / 1000)

    log_initialize(symbol)

    df = update_klines_and_OI(
        client, symbol, interval_str, start_time_reserve, is_OI_included
    )

    df = calc_main_indicators(
        df,
        window_roll_norm_h=NORMALIZATION_PERIOD_H,
        delta_roll_sum_h=DELTA_ROL_SUM_PERIODS_H,
        del_price_roll_sum_h=DEL_PRICE_ROL_SUM_PERIODS_H,
        time_step_sec=TIME_STEP_SEC,
        window_liq_h=LIQUIDATION_DETECT_PERIOD_H
    )
    print(f"calc_main_indicators completed for {symbol}")

    df = calc_delta_price_indicators(
        df,
        delta_price_distr_window_h=WINDOW_FOR_DELTA_PRICE_DISTR_H,
        window_roll_norm_h=NORMALIZATION_PERIOD_H,
        delta_roll_sum_h=DELTA_ROL_SUM_PERIODS_H,
        time_step_sec=TIME_STEP_SEC,
        filename=filename_delta_price
    )

    print(f"calc_delta_price_indicators completed for {symbol}")
