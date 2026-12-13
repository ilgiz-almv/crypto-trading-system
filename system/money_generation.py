from binance.client import Client
import binance_API_func as bapi
import calc_indicators as calc_ind
import time
from datetime import datetime, timedelta, timezone
import pandas as pd
import os
from math import floor
import logging
from tabulate import tabulate
import trade_features_func as tff


def time_resync():
    os.system("net stop w32time")
    os.system("w32tm /unregister")
    os.system("w32tm /register")
    os.system("net start w32time")
    os.system("w32tm /resync")


def log_last_row_by_parts(last_row, n):
    num_columns = len(last_row.columns)

    for i in range(0, num_columns, n):
        # Выбор подмножества столбцов для текущей итерации
        subset_columns = last_row.iloc[:, i:i+n]

        log_message = f"df last row with calculated indicators (columns {i+1} to {min(i+n, num_columns)}):\n" + \
                      f"{tabulate(subset_columns, headers='keys', tablefmt='pipe')}\n"

        logging.info(log_message)


# time_resync()

max_simultaneous_trades = 25
t_lim_to_enter = 0.25  # hours
symbol = 'BTCUSDT'

INTERVAL_STR_5MIN = "5m"
NORMALIZATION_PERIOD_H = 360  # 15 days
LIQUIDATION_DETECT_PERIOD_H = 2.5  # 2.5 hours for 5m interval
DELTA_ROL_SUM_PERIODS_H = [2, 6]  # hours for delta rolling sum calc for 5m interval
DEL_PRICE_ROL_SUM_PERIODS_H = DELTA_ROL_SUM_PERIODS_H + [12, 24, 48]
WINDOW_FOR_DELTA_PRICE_DISTR_H = 1440  # 60 days for 5m interval
TIME_STEP_SEC = int(bapi.convert_to_msec(INTERVAL_STR_5MIN) / 1000)
NUM_DAYS_FOR_5MIN = 80

INTERVAL_STR_30MIN = "30m"
NORMALIZATION_PERIOD_H_30MIN = 720  # 30 days
DELTA_ROL_SUM_PERIODS_H_30MIN = [12, 36]  # hours for delta rolling sum calc for 30m interval
DEL_PRICE_ROL_SUM_PERIODS_H_30MIN = DELTA_ROL_SUM_PERIODS_H_30MIN + [24, 48]
WINDOW_FOR_DELTA_PRICE_DISTR_H_30MIN = 8640  # 360 days
TIME_STEP_SEC_30MIN = int(bapi.convert_to_msec(INTERVAL_STR_30MIN) / 1000)
NUM_DAYS_FOR_30MIN = 400

filename_delta_price_5min = f"hist_data/{symbol}/{INTERVAL_STR_5MIN}/delta_price_indicators_{INTERVAL_STR_5MIN}.csv"
filename_delta_price_30min = f"hist_data/{symbol}/{INTERVAL_STR_30MIN}/delta_price_indicators_{INTERVAL_STR_30MIN}.csv"

sent = 'sentiment'
res_pos = 'resistance_pos'
res_neg = 'resistance_neg'

sent_d = 'sentiment_d'
res_pos_d = 'resistance_pos_d'
res_neg_d = 'resistance_neg_d'

atts_30min = [
    'delta_norm_sum_12h', 'delta_pos_norm_sum_12h',
    'delta_neg_norm_sum_12h', 'delta_d_norm_sum_12h',
    'delta_d_pos_norm_sum_12h', 'delta_d_neg_norm_sum_12h',
    'vol_ln_stand_sum_12h', 'vol_d_ln_stand_sum_12h', 'delta_rel_sum_12h',
    'delta_d_rel_sum_12h', 'delta_norm_sum_36h', 'delta_pos_norm_sum_36h',
    'delta_neg_norm_sum_36h', 'delta_d_norm_sum_36h',
    'delta_d_pos_norm_sum_36h', 'delta_d_neg_norm_sum_36h',
    'vol_ln_stand_sum_36h', 'vol_d_ln_stand_sum_36h', 'delta_rel_sum_36h',
    'delta_d_rel_sum_36h', 'cor_CVD_CVD_d_12h', 'cor_CVD_CVD_d_36h',
    'sentiment_sum_12h', 'resistance_pos_sum_12h', 'resistance_neg_sum_12h',
    'sentiment_d_sum_12h', 'resistance_pos_d_sum_12h',
    'resistance_neg_d_sum_12h', 'sentiment_sum_36h',
    'resistance_pos_sum_36h', 'resistance_neg_sum_36h',
    'sentiment_d_sum_36h', 'resistance_pos_d_sum_36h',
    'resistance_neg_d_sum_36h'
]

path = "trades_info/algo_trading"
log_filename = f"logfile_{symbol}_{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H-%M-%S')}.log"

bapi.log_initialize(symbol, path, log_filename)

client1 = Client(os.environ.get('bk_1'), os.environ.get('bs_1'))
# client2 = Client(os.environ.get('bk_2'), os.environ.get('bs_2'))

# clients = [client1, client2]
clients = [client1]
# usdt_per_trade_clients = [10.0, 10.0]  # PLACEHOLDER (sanitised): original risk amounts removed
usdt_per_trade_clients = [10.0]  # PLACEHOLDER (sanitised): original risk per trade in USDT removed; set your own
filename_act_tr_clients = []
filename_closed_tr_clients = []
trades_clients = []

for i, client in enumerate(clients):
    leverage_info = client.futures_change_leverage(symbol=symbol, leverage=100)
    account_balances = client.futures_account_balance()
    for balance_info in account_balances:
        if balance_info['asset'] == 'USDT':
            usdt_balance = float(balance_info['balance'])
            break
    logging.info(
        f"\nClient_{i+1}"
        f"\nLeverage info: \n{leverage_info}"
        f"\nBalance of USDT = {round(usdt_balance, 2)}\n"
    )

for i in range(len(clients)):
    filename_act_tr_clients.append(f'{path}/actual_trades_client_{i+1}.csv')
    filename_closed_tr_clients.append(f'{path}/closed_trades_client_{i+1}.csv')
    trades_clients.append(pd.DataFrame())

connection_problem = True  # для 1й итерации выставлен True, имитируя разрыв связи, и необходимость обновления данных
first_time_run = True

for i, filename_act_tr in enumerate(filename_act_tr_clients):
    if os.path.isfile(filename_act_tr):
        trades_clients[i] = pd.read_csv(
            filename_act_tr, index_col=0,
            parse_dates=tff.trade_date_columns, sep=';',
            dtype=tff.trade_dtype
        )
        for col in tff.trade_date_columns:
            trades_clients[i][col] = pd.to_datetime(trades_clients[i][col], utc=True)

while True:
    if connection_problem is True:
        df = pd.DataFrame()
        df_30min = pd.DataFrame()
        while df.empty or df_30min.empty:
            if not first_time_run:
                current_time = time.time()  # sec
                next_5min = floor(current_time / 300) * 300 + 300  # sec
                time.sleep(next_5min - current_time + 1)
            else:
                first_time_run = False
            logging.info("\nFor time fixing, before update_klines_and_OI()..\n")
            df = bapi.update_klines_and_OI(
                clients[0], symbol, INTERVAL_STR_5MIN, num_days_to_get=NUM_DAYS_FOR_5MIN
            )
            df_30min = bapi.update_klines_and_OI(
                clients[0], symbol, INTERVAL_STR_30MIN, num_days_to_get=NUM_DAYS_FOR_30MIN
            )
            if df.empty or df_30min.empty:
                logging.error(
                    "\nUnable to update data for df because the server is not responding."
                    "Waiting for next 5 min..\n"
                )
        connection_problem = False
        df = calc_ind.calc_all_indicators(
            df,
            window_roll_norm_h=NORMALIZATION_PERIOD_H,
            delta_roll_sum_h=DELTA_ROL_SUM_PERIODS_H,
            del_price_roll_sum_h=DEL_PRICE_ROL_SUM_PERIODS_H,
            time_step_sec=TIME_STEP_SEC,
            delta_price_distr_window_h=WINDOW_FOR_DELTA_PRICE_DISTR_H,
            window_liq_h=LIQUIDATION_DETECT_PERIOD_H,
            filename_delta_price_ind=filename_delta_price_5min
        )

        df_30min = calc_ind.calc_all_indicators(
            df_30min,
            window_roll_norm_h=NORMALIZATION_PERIOD_H_30MIN,
            delta_roll_sum_h=DELTA_ROL_SUM_PERIODS_H_30MIN,
            del_price_roll_sum_h=DEL_PRICE_ROL_SUM_PERIODS_H_30MIN,
            time_step_sec=TIME_STEP_SEC_30MIN,
            delta_price_distr_window_h=WINDOW_FOR_DELTA_PRICE_DISTR_H_30MIN,
            window_liq_h=None,
            filename_delta_price_ind=filename_delta_price_30min
        )

        last_values_30min = df_30min.loc[df_30min.index[-1], atts_30min]
        df.loc[df.index[-1], atts_30min] = last_values_30min

        step = 1
        logging.info(
            "\n----------"
            f"\nStep: {step}"
            "\n----------\n"
        )
        log_last_row_by_parts(df.tail(1), n=25)
        logging.info(
            "\n" + "---------END-OF-STEP---------" * 10 + "\n"
        )

        current_timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
        csv_filename = f"{path}/df_5min_80days_{current_timestamp}.csv"
        df.to_csv(csv_filename, index=True, sep=';')
        df_30min.to_csv(f"{path}/df_30min_400days_{current_timestamp}.csv", index=True, sep=';')

    step += 1
    # prev_sumOpenInterest = float(df['sumOpenInterest'].iloc[-1])
    prev_sumOpenInterest = None  # чтобы не рассчитывать ОИ
    current_time = time.time()  # sec
    next_5min_s = floor(current_time / 300) * 300 + 300  # sec
    next_1min_s = floor(current_time / 60) * 60 + 60  # sec
    minute_mark = pd.to_datetime(next_5min_s, unit='s', utc=True).minute

    while next_1min_s <= next_5min_s:
        time.sleep(next_1min_s-current_time)
        bapi.save_orderbook_to_csv(
            client, symbol, pd.to_datetime(next_1min_s, unit='s', utc=True),
            f'hist_data/{symbol}/orderbook_depth_aggr',
            limit_spot=5000, limit_perp=1000, aggr_step=25.0
        )
        current_time = time.time()
        next_1min_s = floor(current_time / 60) * 60 + 60  # sec

    logging.info("\nFor time fixing, before get_data_5min()..\n")
    df_5min_last_raw = bapi.get_data_last_raw(
        int(next_5min_s - 300) * 1000, clients[0], symbol, INTERVAL_STR_5MIN, prev_sumOpenInterest
    )
    if df_5min_last_raw.empty:
        # если не получается обновить данные, выставляем флаг, заканчиваем тек. шаг
        connection_problem = True
        logging.error(
            "\nUnable to update data for last 5min "
            "because the server is not responding.\n"
            "Waiting.. and try to connect again.\n"
        )
    else:
        df = df.drop(df.index[0])
        df = pd.concat([df, df_5min_last_raw])
        df = calc_ind.calc_all_indicators_last_row(
            df,
            window_roll_norm_h=NORMALIZATION_PERIOD_H,
            delta_roll_sum_h=DELTA_ROL_SUM_PERIODS_H,
            del_price_roll_sum_h=DEL_PRICE_ROL_SUM_PERIODS_H,
            time_step_sec=TIME_STEP_SEC,
            delta_price_distr_window_h=WINDOW_FOR_DELTA_PRICE_DISTR_H,
            rolling_sum_atts=[sent, res_pos, res_neg, sent_d, res_pos_d, res_neg_d],
            window_liq_h=LIQUIDATION_DETECT_PERIOD_H
        )

    if (minute_mark in [0, 30]) and (not connection_problem):
        logging.info("\nFor time fixing, before get_data_30min()..\n")
        df_30min_last_row = bapi.get_data_last_raw(
            int(next_5min_s - 1800) * 1000, clients[0], symbol, INTERVAL_STR_30MIN, None
        )
        if df_30min_last_row.empty:
            connection_problem = True
            logging.error(
                "\nUnable to update data for last 30min "
                "because the server is not responding.\n"
                "Waiting.. and try to connect again.\n"
            )
        else:
            df_30min = df_30min.drop(df_30min.index[0])
            df_30min = pd.concat([df_30min, df_30min_last_row])
            df_30min = calc_ind.calc_all_indicators_last_row(
                df_30min,
                window_roll_norm_h=NORMALIZATION_PERIOD_H_30MIN,
                delta_roll_sum_h=DELTA_ROL_SUM_PERIODS_H_30MIN,
                del_price_roll_sum_h=DEL_PRICE_ROL_SUM_PERIODS_H_30MIN,
                time_step_sec=TIME_STEP_SEC_30MIN,
                delta_price_distr_window_h=WINDOW_FOR_DELTA_PRICE_DISTR_H_30MIN,
                rolling_sum_atts=[sent, res_pos, res_neg, sent_d, res_pos_d, res_neg_d],
                window_liq_h=None
            )
            last_values_30min = df_30min.loc[df_30min.index[-1], atts_30min]

    if not connection_problem:

        df.loc[df.index[-1], atts_30min] = last_values_30min
        logging.info(
            "\n----------"
            f"\nStep: {step}"
            "\n----------\n"
        )
        log_last_row_by_parts(df.tail(1), n=25)

        trade_direction = calc_ind.check_new_trade(df)
        if trade_direction is not None:
            for i, client in enumerate(clients):
                if len(trades_clients[i]) <= max_simultaneous_trades:
                    new_trade = tff.create_new_trade(
                        symbol, df.index[-1], trade_direction, df['close_d'].iloc[-1], df['atr'].iloc[-1],
                        usdt_per_trade_clients[i]
                    )
                    new_trade = bapi.open_orders(client, new_trade)
                    trades_clients[i] = pd.concat([trades_clients[i], pd.DataFrame([new_trade])]).reset_index(drop=True)
                    for col in tff.trade_date_columns:
                        trades_clients[i][col] = pd.to_datetime(trades_clients[i][col], utc=True)

        for i, client in enumerate(clients):
            logging.info(
                "\n-------------------------"
                f"\nClient_{i+1}"
                f"\nusdt_per_trade: {usdt_per_trade_clients[i]}"
                "\n-------------------------\n"
            )
            if not trades_clients[i].empty:
                logging.info(
                    f"\nTrades BEFORE update:\n"
                    f"{tabulate(trades_clients[i], headers='keys', tablefmt='pipe')}\n\n"
                )
                for index, row in trades_clients[i].iterrows():
                    logging.info(
                        f"\nSection:\n"
                        f"for index, row in trades.iterrows():\n"
                        f"Trade/index = {index}..\n"
                    )
                    trade_dict = row.to_dict()
                    trade_dict = bapi.update_orders_info(client, trade_dict)
                    if trade_dict['limit_status'] in ['FILLED', 'PARTIALLY_FILLED']:
                        logging.info(
                            "\nSection:\n"
                            "if trade_dict['limit_status'] in ['FILLED', 'PARTIALLY_FILLED']:\n"
                        )
                        if (trade_dict['tp_status'] == 'not_created' or trade_dict['stop_status'] == 'not_created'):
                            logging.info(
                                "\nSection:\n"
                                "trade_dict['tp_status'] == 'not_created' or "
                                "trade_dict['stop_status'] == 'not_created':\n"
                                "Try to open stop and take profit again, if not created..\n"
                            )
                            trade_dict = bapi.open_orders(client, trade_dict)

                        if (trade_dict['stop_status'] == 'FILLED' or trade_dict['tp_status'] == 'FILLED'):
                            logging.info(
                                f"\nSection:\n"
                                f"if (trade_dict['stop_status'] == 'FILLED' or trade_dict['tp_status'] == 'FILLED'):\n"
                                f"trade_dict['stop_status'] = {trade_dict['stop_status']}\n"
                                f"trade_dict['tp_status'] = {trade_dict['tp_status']}\n"
                                f"\nCancel remaining orders..\n"
                            )
                            trade_dict = bapi.cancel_orders(client, trade_dict)
                            logging.info(
                                "\nSet trade_dict['limit_status'] to 'CLOSED' because SL or TP has filled.\n"
                            )
                            trade_dict['limit_status'] = 'CLOSED'
                        else:
                            logging.info(
                                f"\nSection:\n"
                                f"if (trade_dict['stop_status'] != 'FILLED' and trade_dict['tp_status'] != 'FILLED'):\n"
                                f"Orders are actual now. Current statuses:\n"
                                f"trade_dict['limit_status'] = {trade_dict['limit_status']}\n"
                                f"trade_dict['stop_status'] = {trade_dict['stop_status']}\n"
                                f"trade_dict['tp_status'] = {trade_dict['tp_status']}\n"
                            )

                            if (
                                (trade_dict['stop_status'] in ['NEW']) and
                                (trade_dict['tp_status'] in ['EXPIRED'])
                            ):
                                trade_dict['tp_status'] = 'not_created'
                                logging.info(
                                    "\nChange the tp_status on not_created beacuse the binance has made it expired\n"
                                    "and try opening the order with the same id again..\n"
                                )
                                trade_dict = bapi.open_orders(client, trade_dict)

                            logging.info("\nChecking the time limit for trade..\n")
                            if ((df.index[-1] - trade_dict['time']) >= timedelta(hours=trade_dict['t_lim'])):
                                logging.info(
                                    f"\nSection:\n"
                                    f"Time for trade is over, "
                                    f"t_lim: {trade_dict['t_lim']}\n"
                                    f"try to close order..\n"
                                )
                                if (
                                    (trade_dict['stop_status'] in ['CANCELED']) and
                                    (trade_dict['tp_status'] in ['EXPIRED'])
                                ):
                                    logging.info(
                                        "\nSet limit status to CLOSED because "
                                        "stop status is CANCELED and "
                                        "tp status is EXPIRED\n"
                                    )
                                    trade_dict['limit_status'] = 'CLOSED'
                                else:
                                    trade_dict = bapi.close_orders(client, trade_dict)

                    elif trade_dict['limit_status'] in ['NEW']:
                        logging.info(
                            "\nSection:\n"
                            "elif trade_dict['limit_status'] in ['NEW']:\n"
                        )
                        if (df.index[-1] - trade_dict['time']) >= timedelta(hours=t_lim_to_enter):
                            logging.info(
                                f"\nSection:\n"
                                f"if (df.index[-1] - trade_dict['time']) >= timedelta(hours=t_lim_to_enter):\n"
                                f"{(df.index[-1] - trade_dict['time'])} >= {timedelta(hours=t_lim_to_enter)}\n"
                                f"\nTime to enter is over, cancel orders..\n"
                            )
                            trade_dict = bapi.cancel_orders(client, trade_dict)
                        else:
                            logging.info(
                                f"\nSection:\n"
                                f"if (df.index[-1] - trade_dict['time']) < timedelta(hours=t_lim_to_enter):\n"
                                f"{(df.index[-1] - trade_dict['time'])} < {timedelta(hours=t_lim_to_enter)}\n"
                                f"\nTime to enter is not over, continue to wait for the opening of orders..\n"
                            )
                            if trade_dict['stop_status'] in ['not_created']:
                                logging.info(
                                    "\nSection:\n"
                                    "if trade_dict['stop_status'] in ['not_created']:\n"
                                    "\nTry to open stop order again..\n"
                                )
                                trade_dict = bapi.open_orders(client, trade_dict)
                    elif trade_dict['limit_status'] in ['not_created']:
                        logging.info(
                            "\nSection:\n"
                            "elif trade_dict['limit_status'] in ['not_created']:\n"
                        )
                        if (df.index[-1] - trade_dict['time']) < timedelta(hours=t_lim_to_enter):
                            logging.info(
                                f"\nSection:\n"
                                f"if (df.index[-1] - trade_dict['time']) < timedelta(hours=t_lim_to_enter):\n"
                                f"{(df.index[-1] - trade_dict['time'])} < {timedelta(hours=t_lim_to_enter)}\n"
                                f"\nTime to enter is not over, try to open orders again..\n"
                            )
                            trade_dict = bapi.open_orders(client, trade_dict)
                        else:
                            logging.info(
                                f"\nSection:\n"
                                f"if (df.index[-1] - trade_dict['time']) >= timedelta(hours=t_lim_to_enter):\n"
                                f"{(df.index[-1] - trade_dict['time'])} >= {timedelta(hours=t_lim_to_enter)}\n"
                                f"\nTime to enter is over, cancel orders..\n"
                            )
                            trade_dict['limit_status'] = 'CANCELED'

                    for col, value in trade_dict.items():
                        trades_clients[i].at[index, col] = value
                    logging.info(
                        f"\nLoop for index={index} completed..\n"
                    )

                logging.info(
                    f"\nTrades AFTER update:\n"
                    f"{tabulate(trades_clients[i], headers='keys', tablefmt='pipe')}\n\n"
                    f"Trades with limit_status in ['CANCELED', 'CLOSED'] will be deleted..\n"
                )

                canceled_closed_trades = trades_clients[i][trades_clients[i]['limit_status'].isin(
                    ['CANCELED', 'CLOSED']
                )]

                if not canceled_closed_trades.empty:
                    bapi.save_to_csv(
                        canceled_closed_trades,
                        filename_closed_tr_clients[i],
                        mode='a' if os.path.isfile(filename_closed_tr_clients[i]) else 'w'
                    )

                # удаляем неактуальные сделки:
                trades_clients[i] = trades_clients[i][
                    ~trades_clients[i]['limit_status'].isin(['CANCELED', 'CLOSED'])
                ].reset_index(drop=True)

                if not trades_clients[i].empty:
                    trades_clients[i].to_csv(filename_act_tr_clients[i], index=True, sep=';')
                elif os.path.isfile(filename_act_tr_clients[i]):
                    os.remove(filename_act_tr_clients[i])
            else:
                logging.info(
                    f"\nThere are no actual trades for client_{i+1}.\n"
                )

        logging.info(
            "\n" + "---------END-OF-STEP---------" * 10 + "\n"
        )
        if minute_mark == 30:
            time_resync()
