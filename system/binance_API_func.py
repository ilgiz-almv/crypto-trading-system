import pandas as pd
import numpy as np
import logging
import math
import glob
import os
from tabulate import tabulate
from datetime import datetime, timedelta, timezone
import time
import trade_features_func as tff


def get_data_last_raw(start_time, client, symbol, interval_str, prev_sumOpenInterest=None, limit=2):

    max_attempts = 10

    spot_data = []
    attempts = 0

    while (len(spot_data) < 2 and attempts < max_attempts):
        try:
            spot_data = client.get_klines(
                symbol=symbol, interval=interval_str, limit=limit, startTime=start_time
            )
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while client.get_klines.\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
        else:
            if len(spot_data) == 2:
                break
            attempts += 1
            logging.info(
                f"\nspot_data | the candle is not ready/closed yet | attempt: {attempts}\n"
                f"{tabulate(spot_data, tablefmt='simple')}\n"
            )
            time.sleep(1)

    if len(spot_data) == 0:
        logging.info(
            "\nspot_data | max attempts reached | nothing was received\n"
        )
        return pd.DataFrame()
    logging.info(
        f"\nspot_data(client.get_klines):\n{tabulate(spot_data, tablefmt='simple')}\n"
    )
    spot_df = pd.DataFrame(
        [spot_data[0]], columns=[
            "time", "open", "high", "low", "close", "volume",
            "close_time", "quote_asset_volume", "number_of_trades",
            "taker_buy_vol", "taker_buy_quote_asset_volume", "ignore"
        ]
    )[["time", "open", "high", "low", "close", "volume", "number_of_trades", "taker_buy_vol"]]

    futures_data = []
    attempts = 0

    while (len(futures_data) < 2 and attempts < max_attempts):
        try:
            futures_data = client.futures_klines(
                symbol=symbol, interval=interval_str, limit=limit, startTime=start_time
            )
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while client.futures_klines.\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
        else:
            if len(futures_data) == 2:
                break
            attempts += 1
            logging.info(
                f"\nfutures_data | the candle is not ready/closed yet | attempt: {attempts}\n"
                f"{tabulate(futures_data, tablefmt='simple')}\n"
            )
            time.sleep(1)

    if len(futures_data) == 0:
        logging.info(
            "\nfutures_data | max attempts reached | nothing was received\n"
        )
        return pd.DataFrame()
    logging.info(
        f"\nfutures_data (client.futures_klines):\n{tabulate(futures_data, tablefmt='simple')}\n"
    )
    futures_df = pd.DataFrame(
        [futures_data[0]], columns=[
            "time_d", "open_d", "high_d", "low_d", "close_d", "volume_d",
            "close_time_d", "quote_asset_volume_d", "number_of_trades_d",
            "taker_buy_vol_d", "taker_buy_quote_asset_volume_d", "ignore_d"
        ]
    )[["open_d", "high_d", "low_d", "close_d", "volume_d", "number_of_trades_d", "taker_buy_vol_d"]]

    merged_table = pd.concat([spot_df, futures_df], axis=1)
    merged_table = merged_table.astype(float)

    interval_int_ms = convert_to_msec(interval_str)
    # добаляем interval_str, чтобы синхронизировать по close
    merged_table["time"] = np.int64(merged_table["time"] + interval_int_ms)

    if prev_sumOpenInterest is not None:
        open_interest_data = []
        attempts = 0
        # присваиваем пред значения для резервного ОИ
        sumOpenInterest = prev_sumOpenInterest
        timestamp_OI_reserve = start_time

        while (len(open_interest_data) < 2 and attempts < max_attempts):
            try:
                open_interest_data = client.futures_open_interest_hist(
                    symbol=symbol, period=interval_str, limit=limit, startTime=start_time
                )
            except Exception as e:
                logging.error(
                    f"\nException occurred while client.futures_open_interest_hist.\n"
                    f"Attempt No {attempts+1}. Exception: {type(e).__name__}\n"
                    f"{str(e)}\n"
                )
            else:
                if len(open_interest_data) == 2:
                    sumOpenInterest = float(open_interest_data[-1]['sumOpenInterest'])
                    logging.info(
                        f"\nopen_interest_data (client.futures_open_interest_hist):\n"
                        f"{tabulate(open_interest_data, tablefmt='simple')}\n"
                        f"sumOpenInterest = open_interest_data[-1]['sumOpenInterest'] = {sumOpenInterest}\n"
                    )
                    break

                logging.info(
                    f"\nopen_interest_data | the candle is not ready/closed yet | attempt: {attempts+1}\n"
                    f"{tabulate(open_interest_data, tablefmt='simple')}\n"
                )
            finally:
                attempts += 1
                if len(open_interest_data) < 2:
                    # пробуем получить резервные онлайн данные,
                    # которые ближе всего к start_time+300000
                    try:
                        logging.info(
                            "\nTry to get reserve open interest: client.futures_open_interest..\n"
                        )
                        open_interest_reserve = client.futures_open_interest(symbol=symbol)
                        logging.info(
                            f"\n{tabulate([open_interest_reserve], headers='keys', tablefmt='simple')}\n"
                        )
                        if (
                            abs(np.int64(open_interest_reserve['time'])-(start_time+300000)) <
                            abs(timestamp_OI_reserve-(start_time+300000))
                        ):
                            timestamp_OI_reserve = np.int64(open_interest_reserve['time'])
                            sumOpenInterest = float(open_interest_reserve['openInterest'])
                            logging.info(
                                f"\nNew timestamp_OI_reserve = open_interest_reserve['time'] = {timestamp_OI_reserve}\n"
                                f"New sumOpenInterest = open_interest_reserve['openInterest'] = {sumOpenInterest}\n"
                            )
                    except Exception as e:
                        logging.error(
                            f"\nException occurred while client.futures_open_interest (NOT HIST)\n"
                            f"Exception: {type(e).__name__}\n"
                            f"{str(e)}\n"
                        )
        if ((sumOpenInterest == prev_sumOpenInterest) and (attempts == max_attempts)):
            logging.info(
                f"\nopen_interest_data | max attempts reached | nothing was received"
                f" | previous value will be used: {sumOpenInterest}\n"
            )

        merged_table["sumOpenInterest"] = sumOpenInterest
    merged_table["time_UTC"] = pd.to_datetime(merged_table["time"], unit='ms', utc=True)
    merged_table.set_index('time_UTC', inplace=True)
    merged_table.drop(columns='time', inplace=True)

    return merged_table


def convert_to_msec(time_str):
    """
    converts "5m", "1h", "3d", "1w" into msec (integer)
    """
    unit = time_str[-1]
    value = int(time_str[:-1])

    if unit == 's':
        return value * 1000
    elif unit == 'm':
        return value * 60 * 1000
    elif unit == 'h':
        return value * 3600 * 1000
    elif unit == 'd':
        return value * 86400 * 1000
    elif unit == 'w':
        return value * 604800 * 1000
    else:
        raise ValueError("Unsupported time format")


def check_and_fill_time_steps(df, start_time, end_time, step, threshold_pct):
    expected_times = pd.date_range(start=pd.to_datetime(start_time, unit='ms', utc=True),
                                   end=pd.to_datetime(end_time, unit='ms', utc=True),
                                   freq=f'{step}ms')
    missing_times = expected_times.difference(df.index)
    missing_times_pct = (len(missing_times) / len(expected_times)) * 100

    logging.info(
        f"\nMissing Times Percentage: {missing_times_pct:.1f}%\n"
    )

    if 0 < missing_times_pct < threshold_pct:
        missing_times_df = pd.DataFrame({'Missing Timestamps': missing_times})
        missing_times_df['Missing Timestamps'] = missing_times_df['Missing Timestamps'].astype(str)

        logging.info(
            f"\nMissing Times:\n{tabulate(missing_times_df, headers='keys', tablefmt='grid')}\n"
        )
        df = df.reindex(df.index.union(expected_times))
    elif missing_times_pct >= threshold_pct:
        logging.error(f"More than {threshold_pct}% of timestamps are missing.")
        df = df.reindex(df.index.union(expected_times))

    return df


def time_info_to_log(start_time, end_time):
    info_df = pd.DataFrame({
        'Parameter': ['start_time', 'end_time', 'start_time (datetime)', 'end_time (datetime)'],
        'Value': [
            start_time,
            end_time,
            pd.to_datetime(start_time, unit='ms', utc=True),
            pd.to_datetime(end_time, unit='ms', utc=True)
        ]
    })

    logging.info(
        f"\nTime Information:\n{tabulate(info_df, headers='keys', tablefmt='grid', showindex=False)}\n"
    )


def data_preparation(df, time_attr, start_time, end_time, step, attributes, threshold_pct, conv_to_close_time=True):
    """
    start_time, end_time, step in msec
    """
    df = df.astype(float)

    logging.info(
        f"\nconv_to_close_time = {conv_to_close_time}:\n"
    )
    time_info_to_log(start_time, end_time)

    summary_data = {'Attribute': [], 'NaN Count': [], 'Zero Count': [], 'NaN Percentage': [], 'Zero Percentage': []}

    for attr in attributes:
        nan_count = df[attr].isna().sum()
        zero_count = df[attr].eq(0).sum()

        total_count = len(df)
        nan_pct = (nan_count / total_count) * 100
        zero_pct = (zero_count / total_count) * 100

        summary_data['Attribute'].append(attr)
        summary_data['NaN Count'].append(nan_count)
        summary_data['Zero Count'].append(zero_count)
        summary_data['NaN Percentage'].append(nan_pct)
        summary_data['Zero Percentage'].append(zero_pct)

        if (nan_pct > threshold_pct) or (zero_pct > threshold_pct):
            logging.error(
                f"\nThe attribute {attr} contains more than {threshold_pct}% of nan or zero values.\n"
            )

    # Преобразование словаря в DataFrame
    summary_df = pd.DataFrame(summary_data)
    logging.info(
        f"\nAttribute Validation Summary:\n{tabulate(summary_df, headers='keys', tablefmt='grid', showindex=False)}\n"
    )

    if conv_to_close_time:
        # Добавляем step к time, чтобы синхронизировать время по close,
        # time будет иметь смысл close time
        df[time_attr] = np.int64(df[time_attr] + step)
        start_time = start_time + step
        end_time = end_time + step
        logging.info(
            "\nTime after shifting to close time:\n"
        )
        time_info_to_log(start_time, end_time)
    else:
        df[time_attr] = np.int64(df[time_attr])

    df["time_UTC"] = pd.to_datetime(df[time_attr], unit='ms', utc=True)
    df.set_index('time_UTC', inplace=True)
    df.sort_index(inplace=True)

    df = check_and_fill_time_steps(df, start_time, end_time, step, threshold_pct)

    mask = df.isna().any(axis=1) | (df == 0).any(axis=1)
    filtered_df = df[mask]

    # Проверка, есть ли строки с NaN или 0
    if not filtered_df.empty:
        indexes_df = pd.DataFrame({'Problematic Indexes': filtered_df.index})

        # Проверка на тип индекса и соответствующее форматирование
        if isinstance(filtered_df.index, pd.DatetimeIndex):
            indexes_df['Problematic Indexes'] = indexes_df['Problematic Indexes'].apply(
                lambda x: x.strftime('%Y-%m-%d %H:%M:%S')
            )

        # Форматирование и вывод в лог
        logging.info(
            f"\nRows with NaN or 0 in any attribute:\n{tabulate(indexes_df, headers='keys', tablefmt='grid')}\n"
        )

        # Замена значений на NaN в исходном DataFrame
        df.loc[mask] = np.nan

    else:
        # Вывод в лог, если таких строк нет
        logging.info("\nNo rows with NaN or 0 in any attribute found.\n")

    # Удаление лишнего столбца time
    df.drop(time_attr, axis=1, inplace=True)

    return df


def convert_time_into_ms(time_input, interval_int_ms):
    logging.info(
        f"\nConverting time = {time_input} into msec UTC (np.int64)..\n"
    )

    if isinstance(time_input, str):
        try:
            # Преобразование строки в объект datetime, учитывая возможное присутствие времени
            time_dt = datetime.strptime(time_input, "%d.%m.%Y %H:%M:%S").replace(tzinfo=timezone.utc)
        except ValueError:
            try:
                # Попытка преобразования без времени, если предыдущий шаг не удался
                time_dt = datetime.strptime(time_input, "%d.%m.%Y").replace(tzinfo=timezone.utc)
            except ValueError:
                # Обработка случая, когда строка не соответствует ни одному из ожидаемых форматов
                raise ValueError(f"{time_input} не соответствует ожидаемому формату даты/времени")
    elif isinstance(time_input, datetime):
        if (
            (time_input.tzinfo is not None and time_input.tzinfo.utcoffset(time_input)) ==
            (timezone.utc.utcoffset(time_input))
        ):
            time_dt = time_input
        else:
            raise ValueError(f"Время {time_input} (datetime) должно быть в UTC")
    elif isinstance(time_input, (int, np.int64)):
        # Преобразование миллисекунд в объект datetime UTC
        # time_dt = datetime.utcfromtimestamp(time_input / 1000).replace(tzinfo=timezone.utc)
        time_dt = datetime.fromtimestamp(time_input / 1000, tz=timezone.utc)
    else:
        raise ValueError("Неподдерживаемый тип времени")

    # Конвертация объекта datetime в UTC timestamp в миллисекундах
    time_ms = np.int64(
        math.floor(time_dt.timestamp() * 1000 / interval_int_ms) * interval_int_ms
    )

    logging.info(
        f"\nNew time (msec) UTC = {time_ms}\n"
    )
    return time_ms


def get_precision(value):
    if '.' in value:
        # Удаляем незначащие нули с конца и возвращаем длину оставшейся части после десятичной точки
        return len(value.split('.')[1].rstrip('0'))
    return 0


def determine_max_precision(df):
    precision_dict = {}
    for column in df.columns:
        # Применяем вспомогательную функцию к каждому элементу столбца через lambda-функцию
        max_precision = df[column].astype(str).apply(lambda x: get_precision(x)).max()
        precision_dict[column] = max_precision
    return precision_dict


def get_max_decimals_dict(precisions_list, time_attr_to_del):
    decimals_df = pd.DataFrame(precisions_list)
    max_decimals_dict = decimals_df.max().to_dict()
    if time_attr_to_del in max_decimals_dict:
        del max_decimals_dict[time_attr_to_del]

    return max_decimals_dict


def get_klines_data(
    client, symbol, interval_str,
    start_time_str, end_time_str=None,
    limit=1000, threshold_pct=5,
    is_futures_included=True
):
    """
    start_time_str, end_time_str should be string of format "%d.%m.%Y %H:%M:%S" or "%d.%m.%Y",
    or datetime (timezone.utc) or int (msec)
    if end_time_str is equal to None, the current time will be taken
    """
    logging.info("\nget_klines_data() run..\n")

    final_df = pd.DataFrame()
    spot_precisions_list = []
    fut_precisions_list = []

    interval_int = convert_to_msec(interval_str)  # in msec

    logging.info(
        f"\nConverting interval_str = {interval_str} into (integer) msec..\n"
        f"interval_int = {interval_int}\n"
    )

    start_time = convert_time_into_ms(start_time_str, interval_int) - interval_int

    if end_time_str is None:
        end_time_close = np.int64(
            math.floor(datetime.now(timezone.utc).timestamp() * 1000 / interval_int) * interval_int
        )
        end_time_open = end_time_close - interval_int
    else:
        end_time_open = convert_time_into_ms(end_time_str, interval_int) - interval_int

    if start_time > end_time_open:
        logging.error(
            f"\nstart_time = {start_time} must be equal or less than end_time_open = {end_time_open}"
        )
        raise ValueError(f"start_time = {start_time} must be equal or less than end_time_open = {end_time_open}")

    max_attempts = 5

    while end_time_open >= start_time:

        start_time_open = end_time_open - (limit - 1) * interval_int

        if start_time_open < start_time:
            start_time_open = start_time

        spot_data = []
        attempts = 0

        while (attempts < max_attempts):
            try:
                if end_time_open != start_time:
                    spot_data = client.get_klines(
                        symbol=symbol, interval=interval_str, limit=limit,
                        startTime=start_time_open, endTime=end_time_open
                    )
                else:
                    spot_data = client.get_klines(
                        symbol=symbol, interval=interval_str, limit=1,
                        startTime=start_time_open
                    )
                break
            except Exception as e:
                attempts += 1
                logging.error(
                    f"\nException occurred while client.get_klines\n"
                    f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                    f"{str(e)}\n"
                )

        if len(spot_data) == 0:
            logging.error(
                "\nspot_data = client.get_klines() | max attempts reached | nothing was received\n"
            )
            return pd.DataFrame()

        if is_futures_included:
            futures_data = []
            attempts = 0

            while (attempts < max_attempts):
                try:
                    if end_time_open != start_time:
                        futures_data = client.futures_klines(
                            symbol=symbol, interval=interval_str, limit=limit,
                            startTime=start_time_open, endTime=end_time_open
                        )
                    else:
                        futures_data = client.futures_klines(
                            symbol=symbol, interval=interval_str, limit=1,
                            startTime=start_time_open
                        )
                    break
                except Exception as e:
                    attempts += 1
                    logging.error(
                        f"\nException occurred while client.futures_klines\n"
                        f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                        f"{str(e)}\n"
                    )

            if len(futures_data) == 0:
                logging.error(
                    "\nfutures_data = client.futures_klines() | max attempts reached | nothing was received\n"
                )
                return pd.DataFrame()

        attributes = ["time", "open", "high", "low", "close", "volume", "number_of_trades", "taker_buy_vol"]
        spot_df = pd.DataFrame(
            spot_data, columns=[
                "time", "open", "high", "low", "close", "volume",
                "close_time", "quote_asset_volume", "number_of_trades",
                "taker_buy_vol", "taker_buy_quote_asset_volume", "ignore"
            ]
        )[attributes]

        logging.info(
            "\nspot_df = data_preparation()..\n"
        )

        spot_decimals_dict = determine_max_precision(spot_df)
        spot_precisions_list.append(spot_decimals_dict)

        spot_df = data_preparation(
            spot_df, 'time', start_time_open, end_time_open,
            interval_int, attributes, threshold_pct,
            conv_to_close_time=True
        )

        if is_futures_included:
            attributes = [
                "time_d", "open_d", "high_d", "low_d", "close_d", "volume_d", "number_of_trades_d", "taker_buy_vol_d"
            ]

            futures_df = pd.DataFrame(
                futures_data, columns=[
                    "time_d", "open_d", "high_d", "low_d", "close_d", "volume_d",
                    "close_time_d", "quote_asset_volume_d", "number_of_trades_d",
                    "taker_buy_vol_d", "taker_buy_quote_asset_volume_d", "ignore_d"
                ]
            )[attributes]

            logging.info(
                "\nfutures_df = data_preparation()..\n"
            )
            fut_decimals_dict = determine_max_precision(futures_df)
            fut_precisions_list.append(fut_decimals_dict)

            futures_df = data_preparation(
                futures_df, 'time_d', start_time_open,
                end_time_open, interval_int, attributes,
                threshold_pct, conv_to_close_time=True
            )

            spot_df = spot_df.join(futures_df, how='outer')

        final_df = pd.concat([spot_df, final_df])
        end_time_open = start_time_open - interval_int

        logging.info(
            f"\nFirst rows in current iteration:\n\n{tabulate(spot_df.head(5), headers='keys', tablefmt='pipe')}\n\n"
            f"Last rows in current iteration:\n\n{tabulate(spot_df.tail(5), headers='keys', tablefmt='pipe')}\n\n"
        )

    max_spot_decimals_dict = get_max_decimals_dict(spot_precisions_list, 'time')

    logging.info(
        "\nMax precisions for spot attributes:\n"
        f"\n{tabulate([max_spot_decimals_dict], headers='keys', tablefmt='pipe')}\n\n"
    )

    if is_futures_included:
        max_fut_decimals_dict = get_max_decimals_dict(fut_precisions_list, 'time_d')
        logging.info(
            "\nMax precisions for futures attributes:\n"
            f"\n{tabulate([max_fut_decimals_dict], headers='keys', tablefmt='pipe')}\n\n"
        )

    logging.info(
        "\nLinear interpolation where it's needed..\n"
    )
    final_df.interpolate(method='linear', inplace=True)

    logging.info(
        "\nRounding with max precisions..\n"
    )
    final_df = final_df.round(max_spot_decimals_dict)

    if is_futures_included:
        final_df = final_df.round(max_fut_decimals_dict)

    if final_df.index.name is None:
        final_df.index.name = 'time_UTC'
    return final_df


def get_sumOpenInterest(
    client, symbol, interval_str,
    start_time_str=None, end_time_str=None,
    limit=500, threshold_pct=5
):
    """
    start_time_str, end_time_str should be string of format "%d.%m.%Y %H:%M:%S" or "%d.%m.%Y",
    or datetime (timezone.utc) or int (msec)
    if start_time_str, or end_time_str is equal to None, the current time will be taken
    """
    logging.info("\nget_sumOpenInterest() run..\n")
    MAX_DAYS_TO_LOAD_MSEC = np.int64(29*24*60*60*1000)
    max_attempts = 5
    final_df = pd.DataFrame()
    OI_precisions_list = []
    interval_int = convert_to_msec(interval_str)  # in msec

    logging.info(
        f"\nConverting interval_str = {interval_str} into (integer) msec..\n"
        f"interval_int = {interval_int}\n"
    )

    current_time_ms = np.int64(
        math.floor(datetime.now(timezone.utc).timestamp() * 1000 / interval_int) * interval_int
    )
    if start_time_str is None:
        start_time_close_initial = current_time_ms - MAX_DAYS_TO_LOAD_MSEC
        logging.info(
            "\nStart_time is None, therefore default value will be used "
            f"(minus 30days from current time {current_time_ms})."
            f"\nStart time in ms = {start_time_close_initial}.\n"
        )
    else:
        start_time_close_initial = convert_time_into_ms(start_time_str, interval_int)

        if current_time_ms - start_time_close_initial > MAX_DAYS_TO_LOAD_MSEC:
            start_time_close_initial = current_time_ms - MAX_DAYS_TO_LOAD_MSEC
            logging.info(
                f"\n{start_time_str} is far from 30 days limit for sumOpenInterest, "
                "therefore default value will be used "
                f"(minus 30days from current time {current_time_ms})."
                f"\nStart time in ms = {start_time_close_initial}.\n"
            )

    if end_time_str is None:
        end_time_close = current_time_ms
    else:
        end_time_close = convert_time_into_ms(end_time_str, interval_int)

    if start_time_close_initial > end_time_close:
        logging.error(
            f"\nstart_time_close_initial = {start_time_close_initial}"
            " must be equal or less than end_time_close = {end_time_close}"
        )
        raise ValueError(
            f"start_time = {start_time_close_initial} must be equal or less than end_time_close = {end_time_close}"
        )

    while end_time_close >= start_time_close_initial:

        start_time_close = end_time_close - (limit - 1) * interval_int

        if start_time_close < start_time_close_initial:
            start_time_close = start_time_close_initial

        open_interest_data = []
        attempts = 0

        while (attempts < max_attempts):
            try:
                open_interest_data = client.futures_open_interest_hist(
                    symbol=symbol, period=interval_str, limit=limit,
                    startTime=start_time_close, endTime=end_time_close
                )
                break
            except Exception as e:
                attempts += 1
                logging.error(
                    f"\nException occurred while client.futures_open_interest_hist\n"
                    f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                    f"{str(e)}\n"
                )

        if len(open_interest_data) == 0:
            logging.error(
                "\nopen_interest_data_24h | max attempts reached | nothing was received\n"
            )
            return pd.DataFrame()

        open_interest_df = pd.DataFrame.from_records(open_interest_data, columns=["timestamp", "sumOpenInterest"])
        attributes = ["sumOpenInterest"]

        logging.info(
            "\nopen_interest_df = data_preparation()..\n"
        )

        OI_decimals_dict = determine_max_precision(open_interest_df)
        OI_precisions_list.append(OI_decimals_dict)

        open_interest_df = data_preparation(
            open_interest_df, 'timestamp', start_time_close, end_time_close,
            interval_int, attributes, threshold_pct, conv_to_close_time=False
        )

        final_df = pd.concat([open_interest_df, final_df])
        end_time_close = start_time_close - interval_int

        logging.info(
            "\nFirst rows in current iteration:\n\n"
            f"{tabulate(open_interest_df.head(5), headers='keys', tablefmt='pipe')}\n\n"
            "Last rows in current iteration:\n\n"
            f"{tabulate(open_interest_df.tail(5), headers='keys', tablefmt='pipe')}\n\n"
        )

    max_OI_decimals_dict = get_max_decimals_dict(OI_precisions_list, 'timestamp')

    logging.info(
        "\nMax precisions for each atributes:\n"
        f"\n{tabulate([max_OI_decimals_dict], headers='keys', tablefmt='pipe')}\n\n"
    )
    logging.info(
        "\nLinear interpolation where it's needed..\n"
    )
    final_df.interpolate(method='linear', inplace=True)

    logging.info(
        "\nRounding with max precisions..\n"
    )
    final_df = final_df.round(max_OI_decimals_dict)

    if final_df.index.name is None:
        final_df.index.name = 'time_UTC'
    return final_df


def check_datetime_utc(t):
    if not isinstance(t, datetime):
        raise ValueError(f"Время {t} должно быть типа datetime.")

    if t.tzinfo is None or t.tzinfo.utcoffset(t) != timedelta(0):
        raise ValueError(f"Время {t} должно быть в часовом поясе UTC!")


def get_path(symbol):
    return f'hist_data/{symbol}'


def log_initialize(symbol, path=None, log_filename=None):
    if path is None:
        path = get_path(symbol)

    if not os.path.exists(path):
        os.makedirs(path)

    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)

    if log_filename is None:
        log_filename = f"{path}/logfile_{symbol}.log"
    else:
        log_filename = f"{path}/{log_filename}"

    logging.basicConfig(
        filename=log_filename, level=logging.INFO,
        format='%(asctime)s:%(levelname)s:%(message)s'
    )


def update_klines_and_OI(
    client, symbol, interval_str, start_time_reserve=None,
    is_OI_included=False, is_futures_included=True, num_days_to_get=None
):
    days_to_update_klines_csv = 10
    days_to_update_OI_csv = 5
    path = get_path(symbol)

    if not os.path.exists(f"{path}/{interval_str}"):
        os.makedirs(f"{path}/{interval_str}")

    df = pd.DataFrame()
    csv_files = glob.glob(f"{path}/{interval_str}/klines*.csv")
    interval_int_ms = convert_to_msec(interval_str)  # in msec
    current_time = datetime.now(timezone.utc)

    # Загрузка и объединение файлов CSV
    for file in csv_files:
        data = pd.read_csv(file, index_col=0, parse_dates=[0], sep=';')
        data.index = pd.to_datetime(data.index, utc=True)
        df = pd.concat([df, data])

    if not df.empty:
        # Удаляем дубликаты и сортируем по времени
        df = df[~df.index.duplicated(keep='first')].sort_index()
        start_time = df.index[-1] + timedelta(milliseconds=interval_int_ms)
    else:
        if start_time_reserve is None:
            raise ValueError(f'start_time_reserve must be specified for new coin {symbol}')
        start_time = datetime.strptime(start_time_reserve, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)

    if current_time > start_time:
        df_upd = get_klines_data(
            client, symbol, interval_str, start_time, current_time,
            is_futures_included=is_futures_included
        )
        if df_upd.empty:
            return pd.DataFrame()
        if df_upd.index[-1] - df_upd.index[0] >= timedelta(days=days_to_update_klines_csv):
            start_date = df_upd.index[0].strftime("%d.%m.%Y")
            end_date = df_upd.index[-1].strftime("%d.%m.%Y")
            filename = f"{path}/{interval_str}/klines_{symbol}_{interval_str}_{start_date}-{end_date}.csv"
            df_upd.to_csv(filename, sep=';', index=True)

        df = pd.concat([df, df_upd])
        df = df[~df.index.duplicated(keep='first')].sort_index()

    if is_OI_included:
        min_interval_str_OI = '5m'
        max_interval_to_load_OI_d = 30  # in days
        min_interval_str_OI_ms = convert_to_msec(min_interval_str_OI)
        path_OI = f"{path}/sumOpenInterest"

        if not os.path.exists(path_OI):
            os.makedirs(path_OI)

        df_OI = pd.DataFrame()
        csv_files = glob.glob(f"{path_OI}/sumOpenInterest*.csv")

        for file in csv_files:
            data = pd.read_csv(file, index_col=0, parse_dates=[0], sep=';')
            data.index = pd.to_datetime(data.index, utc=True)
            df_OI = pd.concat([df_OI, data])

        if not df_OI.empty:
            # Удаляем дубликаты и сортируем по времени
            df_OI = df_OI[~df_OI.index.duplicated(keep='first')].sort_index()

            if (
                (df_OI.index[-1] + timedelta(milliseconds=min_interval_str_OI_ms)) >=
                (current_time - timedelta(days=max_interval_to_load_OI_d))
            ):
                start_time = df_OI.index[-1] + timedelta(milliseconds=min_interval_str_OI_ms)
            else:
                start_time = current_time - timedelta(days=max_interval_to_load_OI_d)
        else:
            start_time = current_time - timedelta(days=max_interval_to_load_OI_d)

        if current_time > start_time:
            df_upd = get_sumOpenInterest(client, symbol, min_interval_str_OI, start_time, current_time)

            if df_upd.index[-1] - df_upd.index[0] >= timedelta(days=days_to_update_OI_csv):
                start_date = df_upd.index[0].strftime("%d.%m.%Y")
                end_date = df_upd.index[-1].strftime("%d.%m.%Y")
                filename = f"{path_OI}/sumOpenInterest_{symbol}_{min_interval_str_OI}_{start_date}-{end_date}.csv"
                df_upd.to_csv(filename, sep=';', index=True)

            df_OI = pd.concat([df_OI, df_upd])
            df_OI = df_OI[~df_OI.index.duplicated(keep='first')].sort_index()

        df = df.join(df_OI['sumOpenInterest'], how='left')
        # df['sumOpenInterest'].update(df_temp['sumOpenInterest'])

    if num_days_to_get is not None:
        end_date_cut = df.index[-1]
        start_date_cut = end_date_cut - pd.Timedelta(days=num_days_to_get)
        if start_date_cut < df.index[0]:
            start_date_cut = df.index[0]
        df = df[start_date_cut:end_date_cut]
    return df


def update_orders_info(client, trade):

    logging.info(
        "\nupdate_orders_info running..\n"
    )
    max_attempts = 5

    limit_info = None
    attempts = 0
    while (
        (trade['limit_status'] in ['NEW', 'PARTIALLY_FILLED']) and
        (limit_info is None) and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to get order info of {trade['limit_id']} (limit_info = client.futures_get_order)..\n"
            )
            limit_info = client.futures_get_order(symbol=trade['symbol'], origClientOrderId=trade['limit_id'])
            logging.info(
                f"\n{tabulate([limit_info], headers='keys', tablefmt='simple')}\n"
            )
            trade['limit_status'] = limit_info['status']
            trade['limit_avgPrice'] = float(limit_info['avgPrice'])
            trade['limit_executedQty'] = float(limit_info['executedQty'])
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while limit_info = client.futures_get_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached. Unable to update order info of {trade['limit_id']}\n"
                )
    stop_info = None
    attempts = 0
    while (
        (trade['stop_status'] in ['NEW']) and
        (stop_info is None) and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to get order info of {trade['stop_id']} (stop_info = client.futures_get_order)..\n"
            )
            stop_info = client.futures_get_order(symbol=trade['symbol'], origClientOrderId=trade['stop_id'])
            logging.info(
                f"\n{tabulate([stop_info], headers='keys', tablefmt='simple')}\n"
            )
            trade['stop_status'] = stop_info['status']
            trade['stop_avgPrice'] = float(stop_info['avgPrice'])
            trade['stop_executedQty'] = float(stop_info['executedQty'])
            if stop_info['status'] in ['FILLED']:
                trade['t_exit'] = pd.to_datetime(stop_info['updateTime'], unit='ms', utc=True)
                trade['reason_exit'] = 'stop_loss'
                trade['duration_h'] = round((trade['t_exit'] - trade['time']).total_seconds() / 3600, 1)
                trade['trade_res'] = tff.calc_trade_res(
                    entry_price=trade['limit_avgPrice'],
                    exit_price=trade['stop_avgPrice'],
                    amount=trade['stop_executedQty'],
                    direction=trade['trade_dir']
                )
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while stop_info = client.futures_get_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached. Unable to update order info of {trade['stop_id']}\n"
                )

    tp_info = None
    attempts = 0
    while (
        (trade['tp_status'] in ['NEW']) and
        (tp_info is None) and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to get order info of {trade['tp_id']} (tp_info = client.futures_get_order)..\n"
            )
            tp_info = client.futures_get_order(symbol=trade['symbol'], origClientOrderId=trade['tp_id'])
            logging.info(
                f"\n{tabulate([tp_info], headers='keys', tablefmt='simple')}\n"
            )
            trade['tp_status'] = tp_info['status']
            trade['tp_avgPrice'] = float(tp_info['avgPrice'])
            trade['tp_executedQty'] = float(tp_info['executedQty'])
            if tp_info['status'] in ['FILLED']:
                trade['t_exit'] = pd.to_datetime(tp_info['updateTime'], unit='ms', utc=True)
                trade['reason_exit'] = 'take_profit'
                trade['duration_h'] = round((trade['t_exit'] - trade['time']).total_seconds() / 3600, 1)
                trade['trade_res'] = tff.calc_trade_res(
                    entry_price=trade['limit_avgPrice'],
                    exit_price=trade['tp_avgPrice'],
                    amount=trade['tp_executedQty'],
                    direction=trade['trade_dir']
                )
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while tp_info = client.futures_get_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached. Unable to update order info of {trade['tp_id']}\n"
                )

    logging.info(
        "\nupdate_orders_info() has completed.\n"
    )

    return trade


def open_orders(client, trade):

    logging.info(
        "\nopen_orders running..\n"
    )

    max_attempts = 5

    if trade['trade_dir'].lower() == 'long':
        side = 'BUY'
        side_opposite = 'SELL'
        positionSide = 'LONG'
    elif trade['trade_dir'].lower() == 'short':
        side = 'SELL'
        side_opposite = 'BUY'
        positionSide = 'SHORT'

    # limit order:
    attempts = 0
    while ((trade['limit_status'] == 'not_created') and (attempts < max_attempts)):
        try:
            logging.info(
                f"\nTry to create LIMIT order {trade['limit_id']} (limit = client.futures_create_order)..\n"
            )
            # limit_order = client.futures_create_order(
            #     symbol=trade['symbol'],
            #     side=side,  # 'BUY' / 'SELL'
            #     positionSide=positionSide,  # 'LONG' / 'SHORT'
            #     type=client.FUTURE_ORDER_TYPE_LIMIT,
            #     timeInForce='GTC',
            #     quantity=trade['coins_amount'],
            #     price=trade['limit_price'],
            #     newClientOrderId=trade['limit_id']
            # )
            limit_order = client.futures_create_order(
                symbol=trade['symbol'],
                side=side,  # 'BUY' / 'SELL'
                positionSide=positionSide,  # 'LONG' / 'SHORT'
                type=client.FUTURE_ORDER_TYPE_MARKET,
                quantity=trade['coins_amount'],
                newClientOrderId=trade['limit_id']
            )
            logging.info(
                f"\n{tabulate([limit_order], headers='keys', tablefmt='simple')}\n"
            )
            trade['limit_status'] = limit_order['status']
            trade['limit_avgPrice'] = float(limit_order['avgPrice'])
            trade['limit_executedQty'] = float(limit_order['executedQty'])
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while limit_order = client.futures_create_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached while limit_order = client.futures_create_order\n"
                    f"LIMIT order {trade['limit_id']} was not created\n"
                    f"LIMIT status = {trade['limit_status']}\n"
                )

    # stop order:
    attempts = 0
    while (
        (trade['limit_status'] in ['NEW', 'FILLED', 'PARTIALLY_FILLED']) and
        (trade['stop_status'] == 'not_created') and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to create STOP order {trade['stop_id']} (stop_order = client.futures_create_order)..\n"
            )
            stop_order = client.futures_create_order(
                symbol=trade['symbol'],
                side=side_opposite,  # 'BUY' / 'SELL'
                positionSide=positionSide,  # 'LONG' / 'SHORT'
                type=client.FUTURE_ORDER_TYPE_STOP_MARKET,
                quantity=trade['coins_amount'],
                stopPrice=trade['stop_price'],
                newClientOrderId=trade['stop_id']
            )
            logging.info(
                f"\n{tabulate([stop_order], headers='keys', tablefmt='simple')}\n"
            )
            trade['stop_status'] = stop_order['status']
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while stop_order = client.futures_create_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached while stop_order = client.futures_create_order\n"
                    f"STOP order {trade['stop_id']} was not created\n"
                    f"STOP status = {trade['stop_status']}\n"
                )
        trade = update_orders_info(client, trade)

    # tp order:
    attempts = 0
    while (
        (trade['limit_status'] in ['FILLED', 'PARTIALLY_FILLED']) and
        (trade['stop_status'] not in ['FILLED']) and
        (trade['tp_status'] == 'not_created') and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to create TAKE PROFIT order {trade['tp_id']} (tp_order = client.futures_create_order)..\n"
            )
            tp_order = client.futures_create_order(
                symbol=trade['symbol'],
                side=side_opposite,  # 'BUY' / 'SELL'
                positionSide=positionSide,  # 'LONG' / 'SHORT'
                type=client.FUTURE_ORDER_TYPE_LIMIT,
                timeInForce='GTC',
                quantity=trade['coins_amount'],
                price=trade['tp_price'],
                newClientOrderId=trade['tp_id']
            )
            logging.info(
                f"\n{tabulate([tp_order], headers='keys', tablefmt='simple')}\n"
            )
            trade['tp_status'] = tp_order['status']

        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while tp_order = client.futures_create_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached while tp_order = client.futures_create_order\n"
                    f"TAKE PROFIT order {trade['tp_id']} was not created\n"
                    f"TAKE PROFIT status = {trade['tp_status']}\n"
                )

    logging.info(
        "\nopen_orders() has completed.\n"
    )
    return trade


def cancel_orders(client, trade):
    logging.info(
        "\ncancel_orders running..\n"
    )

    trade = update_orders_info(client, trade)

    max_attempts = 5
    attempts = 0
    while (
        (trade['limit_status'] in ['NEW', 'PARTIALLY_FILLED']) and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to cancel order {trade['limit_id']} with status = {trade['limit_status']}"
                " (cancel_limit = client.futures_cancel_order)..\n"
            )
            cancel_limit = client.futures_cancel_order(symbol=trade['symbol'], origClientOrderId=trade['limit_id'])
            logging.info(
                f"\n{tabulate([cancel_limit], headers='keys', tablefmt='simple')}\n"
            )
            trade['limit_status'] = cancel_limit['status']
            attempts += 1
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while cancel_limit = client.futures_cancel_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached while cancel_limit = client.futures_cancel_order\n"
                    f"Limit order {trade['limit_id']} was not canceled\n"
                    f"Current status = {trade['limit_status']}\n"
                )

    attempts = 0
    while (
        (trade['stop_status'] in ['NEW']) and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to cancel order {trade['stop_id']} with status = {trade['stop_status']}"
                f" (cancel_stop = client.futures_cancel_order)..\n"
            )
            cancel_stop = client.futures_cancel_order(symbol=trade['symbol'], origClientOrderId=trade['stop_id'])
            logging.info(
                f"\n{tabulate([cancel_stop], headers='keys', tablefmt='simple')}\n"
            )
            trade['stop_status'] = cancel_stop['status']
            attempts += 1
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while cancel_stop = client.futures_cancel_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached while cancel_stop = client.futures_cancel_order\n"
                    f"Stop order {trade['stop_id']} was not canceled\n"
                    f"Current status = {trade['stop_status']}\n"
                )

    attempts = 0
    while (
        (trade['tp_status'] in ['NEW', 'PARTIALLY_FILLED'])
        and (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to cancel order {trade['tp_id']} with status = {trade['tp_status']}"
                f" (cancel_tp = client.futures_cancel_order)..\n"
            )
            cancel_tp = client.futures_cancel_order(symbol=trade['symbol'], origClientOrderId=trade['tp_id'])
            logging.info(
                f"\n{tabulate([cancel_tp], headers='keys', tablefmt='simple')}\n"
            )
            trade['tp_status'] = cancel_tp['status']
            attempts += 1
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while cancel_tp = client.futures_cancel_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    f"\nMax attempts reached while cancel_tp = client.futures_cancel_order\n"
                    f"Take profit order {trade['tp_id']} was not canceled\n"
                    f"Current status = {trade['tp_status']}\n"
                )

    logging.info(
        "\ncancel_orders() has completed.\n"
    )

    return trade


def close_orders(client, trade):

    logging.info(
        "\nclose_orders running..\n"
    )

    max_attempts = 5

    if trade['trade_dir'].lower() == 'long':
        side = 'SELL'
        positionSide = 'LONG'
    elif trade['trade_dir'].lower() == 'short':
        side = 'BUY'
        positionSide = 'SHORT'

    market_order = None
    attempts = 0
    while (
        (trade['limit_status'] in ['FILLED', 'PARTIALLY_FILLED']) and
        ((trade['stop_status'] != 'FILLED') and (trade['tp_status'] != 'FILLED')) and
        (market_order is None) and
        (attempts < max_attempts)
    ):
        try:
            logging.info(
                f"\nTry to close order {trade['limit_id']} (market_order = client.futures_create_order)..\n"
            )

            logging.info(
                f"\nBefore close order, try to update order info of {trade['tp_id']}..\n"
            )
            tp_info = client.futures_get_order(symbol=trade['symbol'], origClientOrderId=trade['tp_id'])
            logging.info(
                f"\n{tabulate([tp_info], headers='keys', tablefmt='simple')}\n"
            )
            market_order = client.futures_create_order(
                symbol=trade['symbol'],
                side=side,  # 'BUY' / 'SELL'
                positionSide=positionSide,  # 'LONG' / 'SHORT'
                type=client.FUTURE_ORDER_TYPE_MARKET,
                quantity=round(
                    trade['limit_executedQty'] - float(tp_info['executedQty']),
                    tff.PERP_AMOUNT_PRECISION[trade['symbol']]
                )
            )
            logging.info(
                f"\nMARKET order (client.futures_create_order):\n\n"
                f"{tabulate([market_order], headers='keys', tablefmt='simple')}\n"
            )

            new_market_info = client.futures_get_order(symbol=trade['symbol'], orderId=market_order['orderId'])
            logging.info(
                f"\nMarket order updated status = {new_market_info['status']}\n"
            )
            if new_market_info['status'] == 'FILLED':
                logging.info(
                    f"\nTry to cancel other orders related to limit {trade['limit_id']}..\n"
                )

                trade['t_exit'] = pd.to_datetime(new_market_info['updateTime'], unit='ms', utc=True)
                trade['reason_exit'] = 'out_of_time'
                trade['duration_h'] = round((trade['t_exit'] - trade['time']).total_seconds() / 3600, 1)
                trade['exit_avgPrice'] = float(new_market_info['avgPrice'])
                trade['exit_executedQty'] = float(new_market_info['executedQty'])
                trade['trade_res'] = tff.calc_trade_res(
                    entry_price=trade['limit_avgPrice'],
                    exit_price=trade['exit_avgPrice'],
                    amount=trade['exit_executedQty'],
                    direction=trade['trade_dir']
                )

                trade = cancel_orders(client, trade)
                trade['limit_status'] = 'CLOSED'
                logging.info(
                    f"\nLimit order {trade['limit_id']} closed by market, status is {trade['limit_status']}.\n"
                )
            else:
                logging.info(
                    f"\nMarket order is not FILLED, try to close order {trade['limit_id']} again..\n"
                )
                market_order = None
                attempts += 1
        except Exception as e:
            attempts += 1
            logging.error(
                f"\nException occurred while market_order = client.futures_create_order\n"
                f"Attempt No {attempts}. Exception: {type(e).__name__}\n"
                f"{str(e)}\n"
            )
            if (attempts == max_attempts):
                logging.error(
                    "\nMax attempts reached while market_order = client.futures_create_order\n"
                    "MARKET order was not created\n"
                )

    logging.info(
        "\nclose_orders() has completed.\n"
    )

    return trade


def save_to_csv(df, filename, mode='w'):
    df.to_csv(filename, mode=mode, header=mode == 'w', index=False, sep=';')


def save_orderbook_to_csv(client, symbol, time_UTC, path, limit_spot=5000, limit_perp=1000, aggr_step=25.0):
    """
    Нужно испавть trim_orderbook и calculate_step_sums, потому что можешь обрезать,
    и если нет заявок на границе последний кусок calculate_step_sums не войдет
    """

    MAX_ORDERBOOK_DEPTH_PCT = 5
    STEP_PCT_SPOT = 0.1
    STEP_PCT_PERP = 0.05

    if symbol == 'BTCUSDT':
        SPOT_PRICE_PRECISION = 2
        PERP_PRICE_PRECISION = 1
    else:
        SPOT_PRICE_PRECISION = PERP_PRICE_PRECISION = 0  # default precision

    def aggregate(df, step, is_bid):
        df['price'] = (df['price'] // step) * step if is_bid else np.where(
            df['price'] % step == 0,
            (df['price'] // step) * step,
            (df['price'] // step + 1) * step
        )
        return df.groupby('price').sum(numeric_only=True).reset_index()

    def trim_orderbook(df, is_bid, is_spot, trim_pct=MAX_ORDERBOOK_DEPTH_PCT):
        price_prec = SPOT_PRICE_PRECISION if is_spot else PERP_PRICE_PRECISION

        max_price = df['price'].max()
        min_price = df['price'].min()

        if is_bid:
            min_price_trim = round(max_price * (100 - trim_pct) / 100, price_prec)
            if min_price_trim > min_price:
                logging.info(f"\nBids trimmed by price {min_price_trim}\n")
                mask = (df['price'] >= min_price_trim)
                return df[mask]
        else:
            max_price_trim = round(min_price * (100 + trim_pct) / 100, price_prec)
            if max_price_trim < max_price:
                logging.info(f"\nAsks trimmed by price {max_price_trim}\n")
                mask = (df['price'] <= max_price_trim)
                return df[mask]
        return df

    def calculate_step_sums(df, is_bid, is_spot):
        if is_spot:
            price_prec = SPOT_PRICE_PRECISION
            step_pct = STEP_PCT_SPOT
        else:
            price_prec = PERP_PRICE_PRECISION
            step_pct = STEP_PCT_PERP

        min_price = df['price'].min()
        max_price = df['price'].max()

        results = []
        i = 1

        if is_bid:
            step_value = round((step_pct / 100.0) * max_price, price_prec)
        else:
            step_value = round((step_pct / 100.0) * min_price, price_prec)

        if is_bid:
            bid0 = max_price
            bid1 = max_price - step_value
            while bid1 >= min_price:
                mask = (df['price'] >= bid1) & (df['price'] <= bid0)
                sum_quantity = df.loc[mask, 'quantity'].sum()
                results.append(
                    {'step_pct_from_bid0': step_pct * i, 'bid0': bid0, 'bid1': bid1, 'sum_qty': sum_quantity}
                )
                i += 1
                bid0 = bid1 - 10 ** (-price_prec)
                bid1 = bid1 - step_value
        else:
            ask0 = min_price
            ask1 = min_price + step_value
            while ask1 <= max_price:
                mask = (df['price'] >= ask0) & (df['price'] <= ask1)
                sum_quantity = df.loc[mask, 'quantity'].sum()
                results.append(
                    {'step_pct_from_ask0': step_pct * i, 'ask0': ask0, 'ask1': ask1, 'sum_qty': sum_quantity}
                )
                i += 1
                ask0 = ask1 + 10 ** (-price_prec)
                ask1 = ask1 + step_value

        return pd.DataFrame(results)

    def get_order_book_with_retries(client, symbol, limit_spot, limit_perp):
        MAX_RETRIES = 10
        for attempt in range(MAX_RETRIES):
            try:
                client_t_before_req = datetime.now(timezone.utc)
                order_book_spot = client.get_order_book(symbol=symbol, limit=limit_spot)
                order_book_perp = client.futures_order_book(symbol=symbol, limit=limit_perp)
                server_time = datetime.fromtimestamp(client.get_server_time()['serverTime'] / 1000, tz=timezone.utc)
                client_t_after_req = datetime.now(timezone.utc)
                break
            except Exception as e:
                logging.error(f"\nError fetching order book (attempt {attempt + 1}): {e}\n")
                time.sleep(0.5)
        else:
            logging.error("\nFailed to fetch order book after multiple retries!\n")
            return None, None, None, None, None
        return order_book_spot, order_book_perp, client_t_before_req, client_t_after_req, server_time

    def save_orderbook(order_book, time_UTC, path, timestamp, is_spot, aggr_step=None):
        suffix = 'spot' if is_spot else 'perp'
        bids = pd.DataFrame(order_book['bids'], columns=['price', 'quantity'], dtype=float)
        asks = pd.DataFrame(order_book['asks'], columns=['price', 'quantity'], dtype=float)

        bids = trim_orderbook(bids, True, is_spot)
        asks = trim_orderbook(asks, False, is_spot)

        bids_step_sums = calculate_step_sums(bids, True, is_spot)
        asks_step_sums = calculate_step_sums(asks, False, is_spot)

        filename_bids_step_sums = f"{path}/step_sums_orderbook_{suffix}_bids_{timestamp}.csv"
        filename_asks_step_sums = f"{path}/step_sums_orderbook_{suffix}_asks_{timestamp}.csv"

        if aggr_step:
            bids = aggregate(bids, aggr_step, True)
            asks = aggregate(asks, aggr_step, False)
            filename_bids = f"{path}/aggr_orderbook_{suffix}_bids_{timestamp}.csv"
            filename_asks = f"{path}/aggr_orderbook_{suffix}_asks_{timestamp}.csv"
        else:
            filename_bids = f"{path}/orderbook_{suffix}_bids_{timestamp}.csv"
            filename_asks = f"{path}/orderbook_{suffix}_asks_{timestamp}.csv"

        bids['time_UTC'] = asks['time_UTC'] = time_UTC
        bids_step_sums['time_UTC'] = asks_step_sums['time_UTC'] = time_UTC

        save_to_csv(bids, filename_bids, mode='a' if os.path.isfile(filename_bids) else 'w')
        save_to_csv(asks, filename_asks, mode='a' if os.path.isfile(filename_asks) else 'w')

        save_to_csv(
            bids_step_sums, filename_bids_step_sums,
            mode='a' if os.path.isfile(filename_bids_step_sums) else 'w'
        )
        save_to_csv(
            asks_step_sums, filename_asks_step_sums,
            mode='a' if os.path.isfile(filename_asks_step_sums) else 'w'
        )

        logging.info(f"\nOrderbook {suffix} saved to {filename_bids} and {filename_asks}\n")

    logging.info("\nsave_orderbook_info_to_csv is running..\n")

    if not os.path.exists(path):
        os.makedirs(path)

    if not isinstance(time_UTC, datetime):
        raise ValueError(f"time_UTC {time_UTC} must be a datetime object")

    timestamp = time_UTC.strftime("%d.%m.%Y")

    order_book_spot, order_book_perp, client_t_before_req, client_t_after_req, server_time = (
        get_order_book_with_retries(client, symbol, limit_spot, limit_perp)
    )

    if order_book_spot and order_book_perp:
        timeinfo_data = {
            'time_UTC': time_UTC,
            'client_time_before_request': client_t_before_req,
            'client_time_after_request': client_t_after_req,
            'server_time_after_request': server_time,
            'last_update_id_spot': order_book_spot['lastUpdateId'],
            'last_update_id_perp': order_book_perp['lastUpdateId'],
            'E_perp': order_book_perp['E'],
            'T_perp': order_book_perp['T']
        }
        save_to_csv(
            pd.DataFrame(timeinfo_data, index=[0]), f"{path}/orderbook_timeinfo_{timestamp}.csv",
            mode='a' if os.path.isfile(f"{path}/orderbook_timeinfo_{timestamp}.csv") else 'w'
        )

        if aggr_step:
            save_orderbook(order_book_spot, time_UTC, path, timestamp, True, aggr_step)
            save_orderbook(order_book_perp, time_UTC, path, timestamp, False, aggr_step)
        else:
            save_orderbook(order_book_spot, time_UTC, path, timestamp, True)
            save_orderbook(order_book_perp, time_UTC, path, timestamp, False)

    else:
        logging.error("\nNo data to save. The orderbook data is empty.\n")
