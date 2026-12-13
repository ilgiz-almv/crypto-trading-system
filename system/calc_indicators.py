import os
import pandas as pd
import numpy as np
# import pandas_ta as ta
import logging


def get_roll_window_of_hour(h, time_step_sec):
    SEC_IN_ONE_HOUR = 3600
    return int(h * SEC_IN_ONE_HOUR / time_step_sec)


def rolling_sum(df, attributes, periods_h, time_step_sec):
    new_cols = pd.DataFrame({}, index=df.index)
    for h in periods_h:
        roll_window = get_roll_window_of_hour(h, time_step_sec)
        for att in attributes:
            new_cols[f'{att}_sum_{h}h'] = df[att].rolling(window=roll_window).sum()
    df = pd.concat([df, new_cols], axis=1)
    return df


def rolling_corr(df, col1, attributes, periods_h, time_step_sec):
    new_cols = pd.DataFrame({}, index=df.index)
    for h in periods_h:
        roll_window = get_roll_window_of_hour(h, time_step_sec)
        for col2 in attributes:
            new_cols[f'cor_{col1}_{col2}_{h}h'] = df[col1].rolling(window=roll_window).corr(df[col2])
    df = pd.concat([df, new_cols], axis=1)
    return df


def rolling_norm(df, attributes, period_h, time_step_sec):
    new_cols = pd.DataFrame({}, index=df.index)
    roll_window = get_roll_window_of_hour(period_h, time_step_sec)
    for att in attributes:
        att_std = df[att].rolling(window=roll_window).std()
        if (att_std == 0).any():
            raise ValueError(f"The standard deviation of the attribute {att} is zero. Cannot perform normalization.")
        new_cols[f'{att}_norm'] = df[att] / att_std
    df = pd.concat([df, new_cols], axis=1)
    return df


def rolling_stand(df, attributes, period_h, time_step_sec):
    new_cols = pd.DataFrame({}, index=df.index)
    roll_window = get_roll_window_of_hour(period_h, time_step_sec)
    for att in attributes:
        rolling_mean = df[att].rolling(window=roll_window).mean()
        rolling_std = df[att].rolling(window=roll_window).std()
        rolling_std = rolling_std.replace(0, 1)
        # Вычисляем стандартизированное значение
        new_cols[f'{att}_stand'] = (df[att] - rolling_mean) / rolling_std
    df = pd.concat([df, new_cols], axis=1)
    return df


# def ema_calc(df, attributes, periods_h, time_step_sec):
#     logging.info(
#         "\nema_calc() run..\n\n"
#     )
#     new_cols = pd.DataFrame({}, index=df.index)

#     for h in periods_h:
#         roll_window = get_roll_window_of_hour(h, time_step_sec)
#         for att in attributes:
#             new_cols[f'{att}_EMA_{roll_window}'] = ta.ema(df[att], length=roll_window)
#     df = pd.concat([df, new_cols], axis=1)
#     logging.info(
#         "\nema_calc() completed..\n\n"
#     )
#     return df


def delta_indicators_calc(df, is_futures_included=True):
    if is_futures_included:
        del_price = df['close_d'] - df['open_d']
        taker_sell_vol_d = df['volume_d'] - df['taker_buy_vol_d']
        delta_d = df['taker_buy_vol_d'] - taker_sell_vol_d
        CVD_d = delta_d.cumsum()
        vol_d_ln = np.log(df['volume_d'])
        delta_d_rel = delta_d / df['volume_d']
    else:
        del_price = df['close'] - df['open']

    vol_ln = np.log(df['volume'])
    taker_sell_vol = df['volume'] - df['taker_buy_vol']
    delta = df['taker_buy_vol'] - taker_sell_vol
    delta_rel = delta / df['volume']
    CVD = delta.cumsum()

    if is_futures_included:
        # Объединяем новые колонки в DataFrame
        new_cols = pd.DataFrame({
            'del_price': del_price,
            'taker_sell_vol': taker_sell_vol,
            'taker_sell_vol_d': taker_sell_vol_d,
            'delta': delta,
            'delta_d': delta_d,
            'CVD': CVD,
            'CVD_d': CVD_d,
            'vol_ln': vol_ln,
            'vol_d_ln': vol_d_ln,
            'delta_rel': delta_rel,
            'delta_d_rel': delta_d_rel
        }, index=df.index)
    else:
        # Объединяем новые колонки в DataFrame
        new_cols = pd.DataFrame({
            'del_price': del_price,
            'taker_sell_vol': taker_sell_vol,
            'delta': delta,
            'CVD': CVD,
            'vol_ln': vol_ln,
            'delta_rel': delta_rel
        }, index=df.index)

    # Объединяем с исходным DataFrame
    df = pd.concat([df, new_cols], axis=1)
    return df


def liquidation_indicators_calc(df, h, time_step_sec):
    logging.info(
        "\nliquidation_indicators_calc() run..\n\n"
    )
    roll_window = get_roll_window_of_hour(h, time_step_sec)
    # price_sma = df['mean_price_d'].rolling(window=roll_window).mean()
    # deviation_d = np.where(
    #     df['close_d'] >= price_sma,
    #     (df['high_d'] - price_sma) / price_sma * 100,
    #     (df['low_d'] - price_sma) / price_sma * 100
    # )

    # OI_rel = (df['sumOpenInterest'] - df['sumOpenInterest'].shift(1)) / df['sumOpenInterest'].shift(1) * 100
    # OI_sma = df['sumOpenInterest'].rolling(window=roll_window).mean()
    # OI_rel_sma = (df['sumOpenInterest'] - OI_sma) / OI_sma * 100

    funding_rate_low = (df['low_d'] - df['low']) / df['low'] * 100
    funding_rate_high = (df['high_d'] - df['high']) / df['high'] * 100
    funding_rate_low_SMA = funding_rate_low.rolling(window=roll_window).mean()
    funding_rate_high_SMA = funding_rate_high.rolling(window=roll_window).mean()

    funding_rate_diff_low = funding_rate_low.diff()
    funding_rate_diff_high = funding_rate_high.diff()

    funding_rate_rel_low = np.where(
        funding_rate_low >= funding_rate_low_SMA,
        abs(funding_rate_low - funding_rate_low_SMA),
        -1 * abs(funding_rate_low - funding_rate_low_SMA)
    )

    funding_rate_rel_high = np.where(
        funding_rate_high >= funding_rate_high_SMA,
        abs(funding_rate_high - funding_rate_high_SMA),
        -1 * abs(funding_rate_high - funding_rate_high_SMA)
    )

    # volume_sma = df['volume'].rolling(window=roll_window).mean()
    # volume_d_sma = df['volume_d'].rolling(window=roll_window).mean()

    # vol_rel_sma = (df['volume'] - volume_sma) / volume_sma * 100
    # vol_d_rel_sma = (df['volume_d'] - volume_d_sma) / volume_d_sma * 100

    # Объединяем новые колонки в DataFrame
    new_cols = pd.DataFrame({
        # 'deviation_d': deviation_d,
        # 'OI_rel': OI_rel,
        # 'OI_rel_sma': OI_rel_sma,
        'funding_rate_diff_low': funding_rate_diff_low,
        'funding_rate_diff_high': funding_rate_diff_high,
        'funding_rate_rel_low': funding_rate_rel_low,
        'funding_rate_rel_high': funding_rate_rel_high,
        # 'vol_rel_sma': vol_rel_sma,
        # 'vol_d_rel_sma': vol_d_rel_sma
    }, index=df.index)

    # Объединяем с исходным DataFrame
    df = pd.concat([df, new_cols], axis=1)

    logging.info(
        "\nliquidation_indicators_calc() completed..\n\n"
    )

    return df


def clamp(value, min_value, max_value):
    return max(min_value, min(value, max_value))


def calc_main_indicators(
    df, window_roll_norm_h, delta_roll_sum_h, del_price_roll_sum_h,
    time_step_sec, window_liq_h=None
):
    logging.info(
        "\ncalc_main_indicators() run..\n\n"
    )
    WINDOW_FOR_ATR_N = 24
    df = delta_indicators_calc(df)
    df = rolling_norm(df, ['delta', 'delta_d', 'del_price'], window_roll_norm_h, time_step_sec)
    df = rolling_stand(df, ['vol_ln', 'vol_d_ln'], window_roll_norm_h, time_step_sec)

    roll_window_of_hour = get_roll_window_of_hour(window_roll_norm_h, time_step_sec)

    delta_pos_norm = np.where(df['delta'] >= 0, df['delta_norm'], 0)
    delta_pos_norm[:roll_window_of_hour-1] = np.nan
    delta_neg_norm = np.where(df['delta'] < 0, df['delta_norm'], 0)
    delta_neg_norm[:roll_window_of_hour-1] = np.nan
    delta_d_pos_norm = np.where(df['delta_d'] >= 0, df['delta_d_norm'], 0)
    delta_d_pos_norm[:roll_window_of_hour-1] = np.nan
    delta_d_neg_norm = np.where(df['delta_d'] < 0, df['delta_d_norm'], 0)
    delta_d_neg_norm[:roll_window_of_hour-1] = np.nan

    mean_price_d = (df['high_d'] + df['low_d'] + df['close_d']) / 3
    mean_price = (df['high'] + df['low'] + df['close']) / 3
    atr = (df['high_d'] - df['low_d']).rolling(window=WINDOW_FOR_ATR_N).mean()

    premium_index = (mean_price_d - mean_price) / mean_price * 100
    # Объединяем новые колонки в DataFrame
    new_cols = pd.DataFrame({
        'delta_pos_norm': delta_pos_norm,
        'delta_neg_norm': delta_neg_norm,
        'delta_d_pos_norm': delta_d_pos_norm,
        'delta_d_neg_norm': delta_d_neg_norm,
        'mean_price': mean_price,
        'mean_price_d': mean_price_d,
        'premium_index': premium_index,
        'atr': atr
    }, index=df.index)
    df = pd.concat([df, new_cols], axis=1)

    df = rolling_stand(df, ['premium_index'], window_roll_norm_h, time_step_sec)
    # df['funding_rate'] = df['premium_index'] + np.clip((0.01 - df['premium_index']), -0.05, 0.05)

    delta_atts = [
        'delta_norm', 'delta_pos_norm', 'delta_neg_norm',
        'delta_d_norm', 'delta_d_pos_norm', 'delta_d_neg_norm',
        'vol_ln_stand', 'vol_d_ln_stand', 'delta_rel', 'delta_d_rel'
    ]
    df = rolling_sum(df, delta_atts, delta_roll_sum_h, time_step_sec)
    df = rolling_sum(df, ['del_price_norm'], del_price_roll_sum_h, time_step_sec)
    df = rolling_corr(df, 'CVD', ['CVD_d'], delta_roll_sum_h, time_step_sec)

    if window_liq_h:
        df = liquidation_indicators_calc(df, window_liq_h, time_step_sec)

    logging.info(
        "\ncalc_main_indicators() completed..\n\n"
    )
    return df


def get_segment_bound(series, mean_val, num_elem):
    total_count = series.count()
    step = num_elem / total_count
    max_val = series.max()
    min_val = series.min()

    if mean_val >= max_val:
        x1 = series.quantile(1 - step)
        x2 = max_val
    elif mean_val <= min_val:
        x1 = min_val
        x2 = series.quantile(step)  # Использование step напрямую без добавления 0
    else:
        q1 = series[series < mean_val].count() / total_count - step
        q1 = max(q1, 0)
        for i in range(num_elem):
            q2 = min(q1 + step, 1)
            x1 = series.quantile(q1)
            x2 = series.quantile(q2)
            mean_segment = series[(series >= x1) & (series <= x2)].mean()
            if (mean_segment >= mean_val) or (q2 == 1):
                break
            q1 += i / total_count  # Исправлено для более читабельного вида

    return x1, x2


def get_sentiment_coef_pos(price_series, price_val):

    q0 = price_series[price_series <= 0].count() / price_series.count()

    if price_val >= 0:
        if q0 < 0.3:
            coef = -0.45
        elif q0 < 0.4:
            coef = -0.2
        else:
            coef = 0.25

        q = q0 + 0.0625
        i = 1
        while q < 1:
            if price_val <= price_series.quantile(q):
                return coef
            q += 0.125
            coef = 0.5 * i
            i += 1

    else:
        if q0 < 0.3:
            coef = -0.9
        elif q0 < 0.4:
            coef = -0.6
        else:
            coef = -0.25

        q = q0 - 0.0625
        i = 1
        while q > 0:
            if price_val >= price_series.quantile(q):
                return coef
            q += -0.125
            if q0 < 0.4:
                coef += -0.5
            else:
                coef = -0.5 * i
                i += 1

    return coef


def get_sentiment_coef_neg(price_series, price_val):

    q0 = price_series[price_series <= 0].count() / price_series.count()

    if price_val >= 0:
        if q0 > 0.7:
            coef = 0.9
        elif q0 > 0.6:
            coef = 0.6
        else:
            coef = 0.25

        q = q0 + 0.0625
        i = 1
        while q < 1:
            if price_val <= price_series.quantile(q):
                return coef
            q += 0.125
            if q0 > 0.6:
                coef += 0.5
            else:
                coef = 0.5 * i
                i += 1

    else:
        if q0 > 0.7:
            coef = 0.45
        elif q0 > 0.6:
            coef = 0.2
        else:
            coef = -0.25

        q = q0 - 0.0625
        i = 1
        while q > 0:
            if price_val >= price_series.quantile(q):
                return coef
            q += -0.125
            coef = -0.5 * i
            i += 1

    return coef


def get_price_distr(df, delta_val, delta_col, price_col):
    x1, x2 = get_segment_bound(df[delta_col], delta_val, 300)
    filtered_data = df[price_col][(df[delta_col] >= x1) & (df[delta_col] <= x2)]
    return filtered_data


def calc_sentiment(
    delta_series, price_series, delta_val, del_price_val
):
    if delta_val >= 0:
        filtered_data = delta_series[delta_series >= 0]
        delta_quantiles = [
            filtered_data.quantile(0.16666),
            filtered_data.quantile(0.33333),
            filtered_data.quantile(0.5),
            filtered_data.quantile(0.66666),
            filtered_data.quantile(0.83333)
        ]
        delta_coef_list = [0.5, 0.6, 0.75, 1, 1.25, 1.5]
        delta_coef = delta_coef_list[-1]

        for i in range(len(delta_quantiles)):
            if delta_val <= delta_quantiles[i]:
                delta_coef = delta_coef_list[i]
                break

        price_coef = get_sentiment_coef_pos(price_series, del_price_val)
    else:
        filtered_data = delta_series[delta_series < 0]
        delta_quantiles = [
            filtered_data.quantile(0.16666),
            filtered_data.quantile(0.33333),
            filtered_data.quantile(0.5),
            filtered_data.quantile(0.66666),
            filtered_data.quantile(0.83333)
        ]
        delta_coef_list = [1.5, 1.25, 1, 0.75, 0.6, 0.5]
        delta_coef = delta_coef_list[-1]

        for i in range(len(delta_quantiles)):
            if delta_val <= delta_quantiles[i]:
                delta_coef = delta_coef_list[i]
                break

        price_coef = get_sentiment_coef_neg(price_series, del_price_val)

    return delta_coef*price_coef


def calc_resistance(delta_series, price_series, delta_val, del_price_val):

    price_quantiles = [
        price_series.quantile(0.125), price_series.quantile(0.25),
        price_series.quantile(0.375), price_series.quantile(0.5),
        price_series.quantile(0.625), price_series.quantile(0.75),
        price_series.quantile(0.875)
    ]

    if delta_val >= 0:
        filtered_data = delta_series[delta_series >= 0]
        delta_quantiles = [
            filtered_data.quantile(0.125), filtered_data.quantile(0.25),
            filtered_data.quantile(0.375), filtered_data.quantile(0.5),
            filtered_data.quantile(0.625), filtered_data.quantile(0.75),
            filtered_data.quantile(0.875)
        ]

        delta_coef_list = [0.25, 0.65, 1.05, 1.45, 1.85, 2.25, 2.65, 3.05]
        delta_coef = delta_coef_list[-1]

        for i in range(len(delta_quantiles)):
            if delta_val <= delta_quantiles[i]:
                delta_coef = delta_coef_list[i]
                break

        price_coef_list = [1, 0.75, 0.5, 0.25, -0.25, -0.5, -0.75, -1]
        price_coef = price_coef_list[-1]
        for i in range(len(price_quantiles)):
            if del_price_val <= price_quantiles[i]:
                price_coef = price_coef_list[i]
                break

    else:
        filtered_data = delta_series[delta_series < 0]
        delta_quantiles = [
            filtered_data.quantile(0.125), filtered_data.quantile(0.25),
            filtered_data.quantile(0.375), filtered_data.quantile(0.5),
            filtered_data.quantile(0.625), filtered_data.quantile(0.75),
            filtered_data.quantile(0.875)
        ]
        delta_coef_list = [3.05, 2.65, 2.25, 1.85, 1.45, 1.05, 0.65, 0.25]
        delta_coef = delta_coef_list[-1]

        for i in range(len(delta_quantiles)):
            if delta_val <= delta_quantiles[i]:
                delta_coef = delta_coef_list[i]
                break

        price_coef_list = [-1, -0.75, -0.5, -0.25, 0.25, 0.5, 0.75, 1]
        price_coef = price_coef_list[-1]
        for i in range(len(price_quantiles)):
            if del_price_val <= price_quantiles[i]:
                price_coef = price_coef_list[i]
                break

    return delta_coef*price_coef


def calc_category(filt_df, direction, val):

    quantiles = [
        filt_df.quantile(0.16666), filt_df.quantile(0.33333),
        filt_df.quantile(0.5), filt_df.quantile(0.66666),
        filt_df.quantile(0.83333)
    ]

    if direction == 'pos':
        discrete_values = [1, 2, 3, 4, 5, 6]
        discr_val = discrete_values[-1]

        for i in range(len(quantiles)):
            if val <= quantiles[i]:
                discr_val = discrete_values[i]
                break
    elif direction == 'neg':
        discrete_values = [6, 5, 4, 3, 2, 1]
        discr_val = discrete_values[-1]

        for i in range(len(quantiles)):
            if val <= quantiles[i]:
                discr_val = discrete_values[i]
                break
    else:
        raise ValueError('direction must be pos or neg!')

    return discr_val


def calc_delta_price_indicators(
    df_initial,
    delta_price_distr_window_h,
    window_roll_norm_h,
    delta_roll_sum_h,
    time_step_sec,
    filename=None
):
    logging.info(
        "\ncalc_delta_price_indicators() run..\n\n"
    )

    if len(delta_roll_sum_h) != 2:
        raise ValueError(f"The length of periods_for_roll_sum_h = {delta_roll_sum_h} must be equal to 2!")

    full_window_h = delta_price_distr_window_h + window_roll_norm_h
    h_short = min(delta_roll_sum_h)
    h_long = max(delta_roll_sum_h)

    del_price_att = 'del_price_norm'
    delta_att = 'delta_norm'
    delta_d_att = 'delta_d_norm'

    delta_pos_short = f'delta_pos_norm_sum_{h_short}h'
    delta_neg_short = f'delta_neg_norm_sum_{h_short}h'
    delta_d_pos_short = f'delta_d_pos_norm_sum_{h_short}h'
    delta_d_neg_short = f'delta_d_neg_norm_sum_{h_short}h'

    delta_pos_long = f'delta_pos_norm_sum_{h_long}h'
    delta_neg_long = f'delta_neg_norm_sum_{h_long}h'
    delta_d_pos_long = f'delta_d_pos_norm_sum_{h_long}h'
    delta_d_neg_long = f'delta_d_neg_norm_sum_{h_long}h'

    input_atts = [
        del_price_att, delta_att, delta_d_att,
        delta_pos_short, delta_neg_short, delta_d_pos_short, delta_d_neg_short,
        delta_pos_long, delta_neg_long, delta_d_pos_long, delta_d_neg_long
    ]

    if not all(col in df_initial.columns for col in input_atts):
        raise ValueError("There are not enough data in the dataframe for calc_delta_price_indicators()")

    sent = 'sentiment'
    res_pos = 'resistance_pos'
    res_neg = 'resistance_neg'

    sent_d = 'sentiment_d'
    res_pos_d = 'resistance_pos_d'
    res_neg_d = 'resistance_neg_d'

    delta_pos_discr_short = f'delta_pos_norm_sum_{h_short}h_discr'
    delta_neg_discr_short = f'delta_neg_norm_sum_{h_short}h_discr'
    delta_d_pos_discr_short = f'delta_d_pos_norm_sum_{h_short}h_discr'
    delta_d_neg_discr_short = f'delta_d_neg_norm_sum_{h_short}h_discr'

    delta_pos_discr_long = f'delta_pos_norm_sum_{h_long}h_discr'
    delta_neg_discr_long = f'delta_neg_norm_sum_{h_long}h_discr'
    delta_d_pos_discr_long = f'delta_d_pos_norm_sum_{h_long}h_discr'
    delta_d_neg_discr_long = f'delta_d_neg_norm_sum_{h_long}h_discr'

    new_atts = [
        sent, res_pos, res_neg,
        sent_d, res_pos_d, res_neg_d,
        delta_pos_discr_short, delta_neg_discr_short,
        delta_d_pos_discr_short, delta_d_neg_discr_short,
        delta_pos_discr_long, delta_neg_discr_long,
        delta_d_pos_discr_long, delta_d_neg_discr_long
    ]

    df = pd.DataFrame(index=df_initial.index)
    # df = df.assign(**{col: pd.NA for col in new_atts})
    df = df.assign(**{col: np.nan for col in new_atts})

    calc_from_scratch = False

    if filename is None:
        logging.info(
            "\ncalc_delta_price_indicators() will be run from scratch\n"
            "because the filename is not included.\n\n"
        )
        calc_from_scratch = True
    elif os.path.exists(filename):
        # Загрузка CSV в df_temp
        df_temp = pd.read_csv(
            filename,
            usecols=['time_UTC'] + new_atts,
            index_col=0, parse_dates=[0], sep=';'
        )
        df_temp.index = pd.to_datetime(df_temp.index, utc=True)

        if (
            ((df_temp.index[-1] - df.index[0]) <= pd.Timedelta(hours=full_window_h)) and
            (df.index[-1] > df_temp.index[-1])
        ):
            raise ValueError(
                f"df_temp.index[-1] - df.index[0] = {df_temp.index[-1] - df.index[0]}, "
                "which are not enough to calculate new data!"
            )
        df.update(df_temp)
        # df = df.join(df_temp, how='left')
        del df_temp
    else:
        logging.info(
            "\ncalc_delta_price_indicators() will be run from scratch\n"
            f"because the file ({filename}) is not found.\n\n"
        )
        calc_from_scratch = True

    if (calc_from_scratch is True) and ((df.index[-1] - df.index[0]) <= pd.Timedelta(hours=full_window_h)):
        raise ValueError(
            f"df.index[-1] - df.index[0] = {df.index[-1] - df.index[0]}, "
            "which are not enough to calculate new data!"
        )

    if any(df[col].isna().any() for col in new_atts):

        for idx, row in df.iterrows():
            if (
                ((idx - df.index[0]) <= pd.Timedelta(hours=full_window_h)) and
                any(pd.isna(row[col]) for col in new_atts)
            ):
                df.at[idx, sent] = 0
                df.at[idx, res_pos] = 0
                df.at[idx, res_neg] = 0
                df.at[idx, sent_d] = 0
                df.at[idx, res_pos_d] = 0
                df.at[idx, res_neg_d] = 0

                df.at[idx, delta_pos_discr_short] = 0
                df.at[idx, delta_neg_discr_short] = 0
                df.at[idx, delta_d_pos_discr_short] = 0
                df.at[idx, delta_d_neg_discr_short] = 0

                df.at[idx, delta_pos_discr_long] = 0
                df.at[idx, delta_neg_discr_long] = 0
                df.at[idx, delta_d_pos_discr_long] = 0
                df.at[idx, delta_d_neg_discr_long] = 0
            elif any(pd.isna(row[col]) for col in new_atts):
                rolling_df = df_initial.loc[
                    (
                        (df_initial.index >= idx - pd.Timedelta(hours=delta_price_distr_window_h)) &
                        (df_initial.index <= idx)
                    ),
                    input_atts
                ]
                delta_val = rolling_df[delta_att].iloc[-1]
                delta_d_val = rolling_df[delta_d_att].iloc[-1]
                del_price_val = rolling_df[del_price_att].iloc[-1]

                price_series = get_price_distr(rolling_df, delta_val, delta_att, del_price_att)
                price_series_d = get_price_distr(rolling_df, delta_d_val, delta_d_att, del_price_att)

                delta_series = rolling_df[delta_att]
                delta_series_d = rolling_df[delta_d_att]

                df.at[idx, sent] = calc_sentiment(delta_series, price_series, delta_val, del_price_val)
                df.at[idx, sent_d] = calc_sentiment(delta_series_d, price_series_d, delta_d_val, del_price_val)

                if delta_val >= 0:
                    df.at[idx, res_pos] = calc_resistance(delta_series, price_series, delta_val, del_price_val)
                    df.at[idx, res_neg] = 0
                else:
                    df.at[idx, res_pos] = 0
                    df.at[idx, res_neg] = calc_resistance(delta_series, price_series, delta_val, del_price_val)

                if delta_d_val >= 0:
                    df.at[idx, res_pos_d] = calc_resistance(delta_series_d, price_series_d, delta_d_val, del_price_val)
                    df.at[idx, res_neg_d] = 0
                else:
                    df.at[idx, res_pos_d] = 0
                    df.at[idx, res_neg_d] = calc_resistance(delta_series_d, price_series_d, delta_d_val, del_price_val)

                df.at[idx, delta_pos_discr_short] = calc_category(
                    rolling_df[delta_pos_short], 'pos', rolling_df[delta_pos_short].iloc[-1]
                )
                df.at[idx, delta_neg_discr_short] = calc_category(
                    rolling_df[delta_neg_short], 'neg', rolling_df[delta_neg_short].iloc[-1]
                )
                df.at[idx, delta_d_pos_discr_short] = calc_category(
                    rolling_df[delta_d_pos_short], 'pos', rolling_df[delta_d_pos_short].iloc[-1]
                )
                df.at[idx, delta_d_neg_discr_short] = calc_category(
                    rolling_df[delta_d_neg_short], 'neg', rolling_df[delta_d_neg_short].iloc[-1]
                )
                df.at[idx, delta_pos_discr_long] = calc_category(
                    rolling_df[delta_pos_long], 'pos', rolling_df[delta_pos_long].iloc[-1]
                )
                df.at[idx, delta_neg_discr_long] = calc_category(
                    rolling_df[delta_neg_long], 'neg', rolling_df[delta_neg_long].iloc[-1]
                )
                df.at[idx, delta_d_pos_discr_long] = calc_category(
                    rolling_df[delta_d_pos_long], 'pos', rolling_df[delta_d_pos_long].iloc[-1]
                )
                df.at[idx, delta_d_neg_discr_long] = calc_category(
                    rolling_df[delta_d_neg_long], 'neg', rolling_df[delta_d_neg_long].iloc[-1]
                )

        if (filename is not None):
            # Создаем условие времени
            time_condition = (df.index - df.index[0]) > pd.Timedelta(hours=full_window_h)

            # Выбираем данные, удовлетворяющие условию
            new_data = df[time_condition][new_atts]

            # Считываем существующие данные из файла
            try:
                existing_data = pd.read_csv(
                    filename, usecols=['time_UTC'] + new_atts, index_col=0, parse_dates=[0], sep=';'
                )
                existing_data.index = pd.to_datetime(existing_data.index, utc=True)
                new_data = pd.concat([existing_data, new_data])
                new_data = new_data[~new_data.index.duplicated(keep='first')].sort_index()
            except FileNotFoundError:
                logging.info(
                    f"\nThe file {filename} is not found and will be created.\n\n"
                )

            new_data.to_csv(filename, index=True, sep=';')

    df = rolling_sum(
        df,
        [sent, res_pos, res_neg, sent_d, res_pos_d, res_neg_d],
        delta_roll_sum_h, time_step_sec
    )

    df_initial = pd.concat([df_initial, df], axis=1)

    logging.info(
        "\ncalc_delta_price_indicators() completed..\n\n"
    )

    return df_initial


def rolling_sum_last_row(df, attributes, periods_h, time_step_sec):
    idx = df.index[-1]
    num_rows = len(df)

    for h in periods_h:
        roll_window = get_roll_window_of_hour(h, time_step_sec)
        start_row = max(0, num_rows - roll_window)

        for att in attributes:
            # Вычисляем сумму напрямую для необходимого сегмента данных
            last_val = df[att].iloc[start_row:].sum()
            # Записываем рассчитанное значение в соответствующий столбец последней строки
            df.at[idx, f'{att}_sum_{h}h'] = last_val
    return df


def rolling_corr_last_row(df, col1, attributes, periods_h, time_step_sec):
    idx = df.index[-1]
    num_rows = len(df)

    for h in periods_h:
        roll_window = get_roll_window_of_hour(h, time_step_sec)
        start_row = max(0, num_rows - roll_window)
        for col2 in attributes:
            correlation = df[col1].iloc[start_row:].corr(df[col2].iloc[start_row:])
            df.at[idx, f'cor_{col1}_{col2}_{h}h'] = correlation
    return df


def rolling_stand_last_row(df, attributes, period_h, time_step_sec):
    idx = df.index[-1]
    num_rows = len(df)
    roll_window = get_roll_window_of_hour(period_h, time_step_sec)
    start_row = max(0, num_rows - roll_window)

    for att in attributes:
        att_std = df[att].iloc[start_row:].std()
        att_mean = df[att].iloc[start_row:].mean()
        if att_std == 0:
            att_std = 1
        df.at[idx, f'{att}_stand'] = (df.at[idx, att] - att_mean) / att_std
    return df


def rolling_norm_last_row(df, attributes, period_h, time_step_sec):
    idx = df.index[-1]
    num_rows = len(df)
    roll_window = get_roll_window_of_hour(period_h, time_step_sec)
    start_row = max(0, num_rows - roll_window)

    for att in attributes:
        att_std = df[att].iloc[start_row:].std()

        if (att_std == 0):
            raise ValueError(f"The standard deviation of the attribute {att} is zero. Cannot perform normalization.")
        df.at[idx, f'{att}_norm'] = df.at[idx, att] / att_std

    return df


# def ema_calc_last_row(df, attributes, periods_h, time_step_sec):
#     logging.info(
#         "\nema_calc_last_row() run..\n\n"
#     )
#     idx = df.index[-1]  # Получаем индекс последней строки
#     num_rows = len(df)

#     for h in periods_h:
#         roll_window = get_roll_window_of_hour(h, time_step_sec)
#         min_rows_needed = roll_window * 10
#         start_row = max(0, num_rows - min_rows_needed)

#         for att in attributes:
#             # Ограничиваем данные до минимально необходимого объема для расчета EMA
#             limited_series = df[att].iloc[start_row:]

#             # Рассчитываем EMA с использованием pandas_ta для ограниченного набора данных
#             ema_series = ta.ema(limited_series, length=roll_window)

#             # Получаем последнее значение расчитанной EMA серии
#             last_ema_value = ema_series.iloc[-1]

#             # Записываем рассчитанное значение EMA в новый столбец для последней строки
#             df.at[idx, f'{att}_EMA_{roll_window}'] = last_ema_value
#     logging.info(
#         "\nema_calc_last_row() completed..\n\n"
#     )
#     return df


def calc_delta_price_indicators_last_row(
    df,
    delta_price_distr_window_h,
    delta_roll_sum_h
):
    logging.info(
        "\ncalc_delta_price_indicators_last_row() run..\n\n"
    )
    h_short = min(delta_roll_sum_h)
    h_long = max(delta_roll_sum_h)

    del_price_att = 'del_price_norm'
    delta_att = 'delta_norm'
    delta_d_att = 'delta_d_norm'

    delta_pos_short = f'delta_pos_norm_sum_{h_short}h'
    delta_neg_short = f'delta_neg_norm_sum_{h_short}h'
    delta_d_pos_short = f'delta_d_pos_norm_sum_{h_short}h'
    delta_d_neg_short = f'delta_d_neg_norm_sum_{h_short}h'

    delta_pos_long = f'delta_pos_norm_sum_{h_long}h'
    delta_neg_long = f'delta_neg_norm_sum_{h_long}h'
    delta_d_pos_long = f'delta_d_pos_norm_sum_{h_long}h'
    delta_d_neg_long = f'delta_d_neg_norm_sum_{h_long}h'

    input_atts = [
        del_price_att, delta_att, delta_d_att,
        delta_pos_short, delta_neg_short, delta_d_pos_short, delta_d_neg_short,
        delta_pos_long, delta_neg_long, delta_d_pos_long, delta_d_neg_long
    ]

    sent = 'sentiment'
    res_pos = 'resistance_pos'
    res_neg = 'resistance_neg'

    sent_d = 'sentiment_d'
    res_pos_d = 'resistance_pos_d'
    res_neg_d = 'resistance_neg_d'

    delta_pos_discr_short = f'delta_pos_norm_sum_{h_short}h_discr'
    delta_neg_discr_short = f'delta_neg_norm_sum_{h_short}h_discr'
    delta_d_pos_discr_short = f'delta_d_pos_norm_sum_{h_short}h_discr'
    delta_d_neg_discr_short = f'delta_d_neg_norm_sum_{h_short}h_discr'

    delta_pos_discr_long = f'delta_pos_norm_sum_{h_long}h_discr'
    delta_neg_discr_long = f'delta_neg_norm_sum_{h_long}h_discr'
    delta_d_pos_discr_long = f'delta_d_pos_norm_sum_{h_long}h_discr'
    delta_d_neg_discr_long = f'delta_d_neg_norm_sum_{h_long}h_discr'

    idx = df.index[-1]
    rolling_df = df.loc[
        (df.index >= idx - pd.Timedelta(hours=delta_price_distr_window_h)) & (df.index <= idx),
        input_atts
    ]
    delta_val = rolling_df.at[idx, delta_att]
    delta_d_val = rolling_df.at[idx, delta_d_att]
    del_price_val = rolling_df.at[idx, del_price_att]

    price_series = get_price_distr(rolling_df, delta_val, delta_att, del_price_att)
    price_series_d = get_price_distr(rolling_df, delta_d_val, delta_d_att, del_price_att)

    delta_series = rolling_df[delta_att]
    delta_series_d = rolling_df[delta_d_att]

    df.at[idx, sent] = calc_sentiment(delta_series, price_series, delta_val, del_price_val)
    df.at[idx, sent_d] = calc_sentiment(delta_series_d, price_series_d, delta_d_val, del_price_val)

    if delta_val >= 0:
        df.at[idx, res_pos] = calc_resistance(delta_series, price_series, delta_val, del_price_val)
        df.at[idx, res_neg] = 0
    else:
        df.at[idx, res_pos] = 0
        df.at[idx, res_neg] = calc_resistance(delta_series, price_series, delta_val, del_price_val)

    if delta_d_val >= 0:
        df.at[idx, res_pos_d] = calc_resistance(delta_series_d, price_series_d, delta_d_val, del_price_val)
        df.at[idx, res_neg_d] = 0
    else:
        df.at[idx, res_pos_d] = 0
        df.at[idx, res_neg_d] = calc_resistance(delta_series_d, price_series_d, delta_d_val, del_price_val)

    df.at[idx, delta_pos_discr_short] = calc_category(
        rolling_df[delta_pos_short], 'pos', rolling_df[delta_pos_short].iloc[-1]
    )
    df.at[idx, delta_neg_discr_short] = calc_category(
        rolling_df[delta_neg_short], 'neg', rolling_df[delta_neg_short].iloc[-1]
    )
    df.at[idx, delta_d_pos_discr_short] = calc_category(
        rolling_df[delta_d_pos_short], 'pos', rolling_df[delta_d_pos_short].iloc[-1]
    )
    df.at[idx, delta_d_neg_discr_short] = calc_category(
        rolling_df[delta_d_neg_short], 'neg', rolling_df[delta_d_neg_short].iloc[-1]
    )
    df.at[idx, delta_pos_discr_long] = calc_category(
        rolling_df[delta_pos_long], 'pos', rolling_df[delta_pos_long].iloc[-1]
    )
    df.at[idx, delta_neg_discr_long] = calc_category(
        rolling_df[delta_neg_long], 'neg', rolling_df[delta_neg_long].iloc[-1]
    )
    df.at[idx, delta_d_pos_discr_long] = calc_category(
        rolling_df[delta_d_pos_long], 'pos', rolling_df[delta_d_pos_long].iloc[-1]
    )
    df.at[idx, delta_d_neg_discr_long] = calc_category(
        rolling_df[delta_d_neg_long], 'neg', rolling_df[delta_d_neg_long].iloc[-1]
    )

    logging.info(
        "\ncalc_delta_price_indicators_last_row() completed..\n\n"
    )

    return df


def delta_indicators_calc_last_row(df):
    idx = df.index[-1]
    idx_prev = df.index[-2]

    df.at[idx, 'del_price'] = df.at[idx, 'close_d'] - df.at[idx, 'open_d']
    df.at[idx, 'taker_sell_vol'] = df.at[idx, 'volume'] - df.at[idx, 'taker_buy_vol']
    df.at[idx, 'taker_sell_vol_d'] = df.at[idx, 'volume_d'] - df.at[idx, 'taker_buy_vol_d']
    df.at[idx, 'delta'] = df.at[idx, 'taker_buy_vol'] - df.at[idx, 'taker_sell_vol']
    df.at[idx, 'delta_d'] = df.at[idx, 'taker_buy_vol_d'] - df.at[idx, 'taker_sell_vol_d']
    df.at[idx, 'CVD'] = df.at[idx_prev, 'CVD'] + df.at[idx, 'delta']
    df.at[idx, 'CVD_d'] = df.at[idx_prev, 'CVD_d'] + df.at[idx, 'delta_d']
    df.at[idx, 'vol_ln'] = np.log(df.at[idx, 'volume'])
    df.at[idx, 'vol_d_ln'] = np.log(df.at[idx, 'volume_d'])
    df.at[idx, 'delta_rel'] = df.at[idx, 'delta'] / df.at[idx, 'volume']
    df.at[idx, 'delta_d_rel'] = df.at[idx, 'delta_d'] / df.at[idx, 'volume_d']
    return df


def liquidation_indicators_calc_last_row(df, h, time_step_sec):
    logging.info(
        "\nliquidation_indicators_calc_last_row() run..\n\n"
    )
    idx = df.index[-1]
    idx_prev = df.index[-2]
    num_rows = len(df)
    roll_window = get_roll_window_of_hour(h, time_step_sec)
    start_row = num_rows - roll_window

    # price_sma = df['mean_price_d'].iloc[start_row:].mean()

    # if df.at[idx, 'close_d'] >= price_sma:
    #     df.at[idx, 'deviation_d'] = (df.at[idx, 'high_d'] - price_sma) / price_sma * 100
    # else:
    #     df.at[idx, 'deviation_d'] = (df.at[idx, 'low_d'] - price_sma) / price_sma * 100
    # s_oi = 'sumOpenInterest'
    # df.at[idx, 'OI_rel'] = (df.at[idx, s_oi] - df.at[idx_prev, s_oi]) / df.at[idx_prev, s_oi] * 100
    # OI_sma = df[s_oi].iloc[start_row:].mean()
    # df.at[idx, 'OI_rel_sma'] = (df.at[idx, s_oi] - OI_sma) / OI_sma * 100

    funding_rate_low = (df.at[idx, 'low_d'] - df.at[idx, 'low']) / df.at[idx, 'low'] * 100
    funding_rate_low_prev = (df.at[idx_prev, 'low_d'] - df.at[idx_prev, 'low']) / df.at[idx_prev, 'low'] * 100
    funding_rate_high = (df.at[idx, 'high_d'] - df.at[idx, 'high']) / df.at[idx, 'high'] * 100
    funding_rate_high_prev = (df.at[idx_prev, 'high_d'] - df.at[idx_prev, 'high']) / df.at[idx_prev, 'high'] * 100
    funding_rate_low_SMA = (
        ((df['low_d'].iloc[start_row:] - df['low'].iloc[start_row:]) / df['low'].iloc[start_row:] * 100).mean()
    )
    funding_rate_high_SMA = (
        ((df['high_d'].iloc[start_row:] - df['high'].iloc[start_row:]) / df['high'].iloc[start_row:] * 100).mean()
    )

    df.at[idx, 'funding_rate_diff_low'] = funding_rate_low - funding_rate_low_prev
    df.at[idx, 'funding_rate_diff_high'] = funding_rate_high - funding_rate_high_prev

    if funding_rate_low >= funding_rate_low_SMA:
        df.at[idx, 'funding_rate_rel_low'] = abs(funding_rate_low - funding_rate_low_SMA)
    else:
        df.at[idx, 'funding_rate_rel_low'] = -1 * abs(funding_rate_low - funding_rate_low_SMA)

    if funding_rate_high >= funding_rate_high_SMA:
        df.at[idx, 'funding_rate_rel_high'] = abs(funding_rate_high - funding_rate_high_SMA)
    else:
        df.at[idx, 'funding_rate_rel_high'] = -1 * abs(funding_rate_high - funding_rate_high_SMA)

    # volume_sma = df['volume'].iloc[start_row:].mean()
    # volume_d_sma = df['volume_d'].iloc[start_row:].mean()

    # df.at[idx, 'vol_rel_sma'] = (df.at[idx, 'volume'] - volume_sma) / volume_sma * 100
    # df.at[idx, 'vol_d_rel_sma'] = (df.at[idx, 'volume_d'] - volume_d_sma) / volume_d_sma * 100

    logging.info(
        "\nliquidation_indicators_calc_last_row() completed..\n\n"
    )

    return df


def calc_main_indicators_last_row(
    df, window_roll_norm_h, delta_roll_sum_h, del_price_roll_sum_h,
    time_step_sec, window_liq_h
):
    logging.info(
        "\ncalc_main_indicators_last_row() run..\n\n"
    )
    idx = df.index[-1]
    WINDOW_FOR_ATR_N = 24
    start_row = len(df) - WINDOW_FOR_ATR_N
    df = delta_indicators_calc_last_row(df)
    df = rolling_norm_last_row(df, ['delta', 'delta_d', 'del_price'], window_roll_norm_h, time_step_sec)
    df = rolling_stand_last_row(df, ['vol_ln', 'vol_d_ln'], window_roll_norm_h, time_step_sec)

    if df.at[idx, 'delta'] >= 0:
        df.at[idx, 'delta_pos_norm'] = df.at[idx, 'delta_norm']
        df.at[idx, 'delta_neg_norm'] = 0
    else:
        df.at[idx, 'delta_pos_norm'] = 0
        df.at[idx, 'delta_neg_norm'] = df.at[idx, 'delta_norm']

    if df.at[idx, 'delta_d'] >= 0:
        df.at[idx, 'delta_d_pos_norm'] = df.at[idx, 'delta_d_norm']
        df.at[idx, 'delta_d_neg_norm'] = 0
    else:
        df.at[idx, 'delta_d_pos_norm'] = 0
        df.at[idx, 'delta_d_neg_norm'] = df.at[idx, 'delta_d_norm']

    df.at[idx, 'mean_price_d'] = (df.at[idx, 'high_d'] + df.at[idx, 'low_d'] + df.at[idx, 'close_d']) / 3
    df.at[idx, 'mean_price'] = (df.at[idx, 'high'] + df.at[idx, 'low'] + df.at[idx, 'close']) / 3

    df.at[idx, 'atr'] = (df['high_d'].iloc[start_row:] - df['low_d'].iloc[start_row:]).mean()
    df.at[idx, 'premium_index'] = (
        (df.at[idx, 'mean_price_d'] - df.at[idx, 'mean_price']) / df.at[idx, 'mean_price'] * 100
    )

    delta_atts = [
        'delta_norm', 'delta_pos_norm', 'delta_neg_norm',
        'delta_d_norm', 'delta_d_pos_norm', 'delta_d_neg_norm',
        'vol_ln_stand', 'vol_d_ln_stand', 'delta_rel', 'delta_d_rel'
    ]
    df = rolling_sum_last_row(df, delta_atts, delta_roll_sum_h, time_step_sec)
    df = rolling_sum_last_row(df, ['del_price_norm'], del_price_roll_sum_h, time_step_sec)
    df = rolling_stand_last_row(df, ['premium_index'], window_roll_norm_h, time_step_sec)
    df = rolling_corr_last_row(df, 'CVD', ['CVD_d'], delta_roll_sum_h, time_step_sec)

    if window_liq_h:
        df = liquidation_indicators_calc_last_row(df, window_liq_h, time_step_sec)

    logging.info(
        "\ncalc_main_indicators_last_row() completed..\n\n"
    )
    return df


def cond_sum(cond, window_):
    cond_as_int = cond.astype(int)
    cond_res = cond_as_int.rolling(window=window_, min_periods=1).sum() == window_
    return cond_res


def cond_sum_1(cond, window_):
    cond_as_int = cond.astype(int)
    cond_res = cond_as_int.rolling(window=window_, min_periods=1).sum() >= 1
    return cond_res


def trigger_short_calc(df_initial, only_last_row=False):
    sfp_window = 48
    if only_last_row:
        df = df_initial.iloc[-(sfp_window+2):]
    else:
        df = df_initial

    no_nan_in_row = df.notna().all(axis=1)
    quantile_t0 = df['high_d'].rolling(window=sfp_window, min_periods=1).quantile(0.9)

    cond1 = ((df['vol_d_ln_stand'] >= 2) & (df['delta_d_norm'] >= 2)) | (df['vol_d_ln_stand'] >= 3)
    cond2 = df['high_d'] >= quantile_t0

    cond3 = cond1 & cond2

    cond4 = cond3.rolling(window=sfp_window, min_periods=1).apply(lambda x: x.any(), raw=False).shift(1).astype(bool)

    max_high_last = df['high_d'].rolling(window=sfp_window, min_periods=1).max().shift(1)

    trimming_30min = ~(
        (df['delta_d_rel_sum_36h'] <= -1.931) |
        (df['sentiment_sum_36h'] <= -37.684) |
        (df['delta_neg_norm_sum_36h'] >= -6.173) |
        (df['resistance_pos_d_sum_12h'] >= 17.025) |
        (df['resistance_neg_sum_36h'] >= 24.037) |
        (df['delta_d_rel_sum_12h'] <= -0.973) |
        (df['delta_d_rel_sum_12h'] >= 1.015) |
        (df['sentiment_sum_12h'] <= -15.684) |
        (df['sentiment_sum_12h'] >= 24.525) |
        (df['delta_d_norm_sum_12h'] >= 21.48) |
        (df['sentiment_d_sum_12h'] <= -16.202) |
        (df['sentiment_d_sum_12h'] >= 29.659) |
        (df['delta_rel_sum_36h'] <= -7.065) |
        (df['resistance_neg_d_sum_12h'] >= 14.449) |
        (df['sentiment_d_sum_36h'] >= 54.199) |
        (df['delta_d_neg_norm_sum_12h'] <= -18.78) |
        (df['cor_CVD_CVD_d_12h'] <= -0.678) |
        (df['resistance_pos_sum_12h'] <= -14.112) |
        (df['delta_neg_norm_sum_12h'] >= -2.056) |
        (df['delta_rel_sum_12h'] >= 1.312) |
        (df['cor_CVD_CVD_d_12h'] >= 0.984)
    )

    trim_5min = ~(
        (df['premium_index'] <= -0.082) |
        (df['delta_d_pos_norm_sum_2h'] <= 4.116) |
        (df['delta_d_pos_norm_sum_2h'] >= 51.043) |
        (df['delta_rel_sum_2h'] <= -2.633) |
        (df['delta_d_neg_norm_sum_6h'] <= -47.934) |
        (df['del_price_norm_sum_24h'] <= -16.662) |
        (df['resistance_neg_sum_2h'] <= -10.237) |
        (df['resistance_neg_sum_2h'] >= 7.775) |
        (df['resistance_neg_sum_6h'] >= 15.625) |
        (df['resistance_neg_d_sum_2h'] <= -8.337) |
        (df['resistance_neg_d_sum_2h'] >= 13.687) |
        (df['resistance_pos_sum_6h'] <= -34.962) |
        (df['resistance_pos_sum_6h'] >= 22.437) |
        (df['sentiment_d_sum_6h'] <= -19.81) |
        (df['delta_d_norm'] >= 13.194) |
        (df['del_price_norm'] >= 9.754) |
        (df['delta_d_norm_sum_2h'] >= 43.045) |
        (df['delta_d_norm_sum_6h'] >= 38.089) |
        (df['delta_d_pos_norm_sum_6h'] >= 60.997) |
        (df['delta_d_pos_norm_sum_6h'] <= 10.936) |
        (df['vol_ln_stand_sum_6h'] >= 93.043) |
        (df['vol_d_ln_stand_sum_6h'] >= 92.996) |
        (df['del_price_norm_sum_12h'] >= 56.885) |
        (df['del_price_norm_sum_48h'] >= 62.155) |
        (df['cor_CVD_CVD_d_2h'] >= 0.982) |
        (df['funding_rate_diff_low'] >= 0.118) |
        (df['resistance_pos_d_sum_2h'] >= 12.712) |
        (df['resistance_pos_d_sum_6h'] >= 28.725) |
        (df['delta_neg_norm_sum_6h'] <= -78.823) |
        (df['sentiment_sum_6h'] <= -15.615) |
        (df['sentiment_sum_2h'] <= -8.874) |
        (df['resistance_pos_d_sum_2h'] <= -28.062) |
        (df['resistance_pos_d_sum_6h'] <= -60.737)
    )

    trim_additional = ~(
        (df['delta_d_rel_sum_6h'] <= -2.88) |
        (df['delta_norm_sum_12h'] <= -10.218) |
        (df['resistance_pos_sum_36h'] <= -18.837) |
        (df['resistance_neg_d_sum_36h'] <= -23.099) |
        (df['delta_neg_norm_sum_12h'] >= -2.371) |
        (df['resistance_neg_sum_12h'] >= 9.449) |
        (df['sentiment_d_sum_12h'] <= -11.927)
    )

    trim_subset1 = ~(
        (
            (df['delta_rel_sum_6h'] <= -0.044486) &
            (
                (df['vol_ln_stand_sum_36h'] <= -56.586) |
                (df['resistance_neg_sum_12h'] <= -5.5) |
                (df['delta_d_norm_sum_6h'] >= 21.819) |
                (df['del_price_norm_sum_6h'] >= 19.123) |
                (df['del_price_norm_sum_12h'] >= 24.929) |
                (df['delta_d_pos_norm_sum_12h'] >= 15.64) |
                (df['delta_rel_sum_12h'] >= 0.599) |
                (df['resistance_pos_d_sum_36h'] >= 20.324)
            )
        ) |
        (
            (df['delta_rel_sum_6h'] > -0.044486) &
            (
                (df['delta_neg_norm_sum_6h'] >= -6.93)
            )
        )
    )

    trim_subset2 = ~(
        (df['resistance_neg_sum_36h'] <= -2.880656) &
        (df['resistance_neg_sum_12h'] >= 4.174)
    )

    trigger = (
        no_nan_in_row &
        (
            cond3 |
            (
                cond4 & (df['high_d'] > max_high_last) &
                (
                    ((df['delta_d_norm'] >= 1.7) & (df['vol_d_ln_stand'] >= 1.7)) | (df['vol_d_ln_stand'] >= 2.5)
                )
            )
        ) & trim_5min & trimming_30min & trim_additional & trim_subset1 & trim_subset2
    )

    # lag_for_signal_h = 0.5
    # trigger = []
    # last_true_time = None
    # for idx, row in df.iterrows():
    #     trigger.append(False)
    #     if trigger_short[idx]:
    #         if last_true_time is None or (idx - last_true_time) >= pd.Timedelta(hours=lag_for_signal_h):
    #             trigger[-1] = True
    #             last_true_time = idx

    if only_last_row:
        return trigger.iloc[-1]
    else:
        new_attr = 'trigger_short'
        if new_attr in df_initial.columns:
            df_initial = df_initial.drop(new_attr, axis=1)

        df_initial = pd.concat([df_initial, trigger.rename(new_attr)], axis=1)
        # df_initial[new_attr] = trigger
        return df_initial


def trigger_long_calc(df_initial, only_last_row=False):
    sfp_window = 48
    if only_last_row:
        df = df_initial.iloc[-(sfp_window+2):]
    else:
        df = df_initial

    no_nan_in_row = df.notna().all(axis=1)

    quantile_t0 = df['low_d'].rolling(window=sfp_window, min_periods=1).quantile(0.1)

    cond1 = ((df['vol_d_ln_stand'] >= 2) & (df['delta_d_norm'] <= -2)) | (df['vol_d_ln_stand'] >= 3)
    cond2 = df['low_d'] <= quantile_t0
    cond3 = cond1 & cond2
    cond4 = cond3.rolling(window=sfp_window, min_periods=1).apply(lambda x: x.any(), raw=False).shift(1).astype(bool)
    min_low_last = df['low_d'].rolling(window=sfp_window, min_periods=1).min().shift(1)

    trim_30min = ~(
        (df['sentiment_sum_12h'] <= -31.399) |
        (df['delta_pos_norm_sum_12h'] >= 22.957) |
        (df['delta_pos_norm_sum_12h'] >= 26.134) |
        (df['delta_norm_sum_36h'] >= 23.52) |
        (df['delta_norm_sum_36h'] <= -56.407) |
        (df['delta_d_rel_sum_36h'] >= 2.483) |
        (df['cor_CVD_CVD_d_12h'] >= 0.991) |
        (df['sentiment_d_sum_36h'] <= -62.947) |
        (df['resistance_pos_sum_12h'] >= 16.375) |
        (df['delta_neg_norm_sum_36h'] <= -65.691) |
        (df['delta_d_pos_norm_sum_36h'] <= 6.999) |
        (df['vol_ln_stand_sum_36h'] <= -84.333) |
        (df['delta_pos_norm_sum_36h'] >= 60.449) |
        (df['delta_pos_norm_sum_36h'] <= 4.266) |
        (df['resistance_neg_d_sum_12h'] >= 15.774) |
        (df['resistance_pos_sum_36h'] >= 30.65) |
        (df['delta_rel_sum_12h'] <= -2.44) |
        (df['delta_d_neg_norm_sum_12h'] <= -22.302) |
        (df['delta_norm_sum_12h'] >= 14.852) |
        (df['delta_d_rel_sum_12h'] >= 0.756)
    )

    trim_5min = ~(
        (df['delta_d_pos_norm_sum_2h'] <= 0.914) |
        (df['delta_d_pos_norm_sum_2h'] >= 17.597) |
        (df['delta_d_rel_sum_2h'] <= -2.942) |
        (df['delta_neg_norm_sum_6h'] <= -99.753) |
        (df['delta_d_rel_sum_6h'] <= -5.688) |
        (df['cor_CVD_CVD_d_2h'] <= -0.336) |
        (df['funding_rate_rel_high'] <= -0.129) |
        (df['resistance_neg_sum_6h'] <= -46.862) |
        (df['sentiment_d_sum_6h'] <= -69.309) |
        (df['sentiment_d_sum_6h'] >= 26.814) |
        (df['delta_pos_norm_sum_2h'] >= 18.688) |
        (df['delta_neg_norm_sum_2h'] >= -3.416) |
        (df['delta_d_norm_sum_2h'] >= 1.762) |
        (df['delta_d_norm_sum_6h'] >= 12.419) |
        (df['vol_ln_stand_sum_6h'] >= 118.642) |
        (df['vol_d_ln_stand_sum_6h'] >= 121.296) |
        (df['del_price_norm_sum_2h'] >= 0.813) |
        (df['resistance_pos_sum_6h'] >= 23.099) |
        (df['resistance_pos_d_sum_6h'] >= 21.65) |
        (df['delta_rel'] <= -0.55) |
        (df['delta_d_pos_norm_sum_6h'] <= 5.015) |
        (df['resistance_neg_d_sum_6h'] <= -60.174)
    )

    trim_additional = ~(
        (df['delta_norm_sum_2h'] >= 2.904) |
        (df['delta_pos_norm_sum_2h'] >= 15.313)
    )

    trim_subset1 = ~(
        (
            (df['delta_d_rel_sum_36h'] > -0.486022) &
            (
                (df['delta_d_pos_norm_sum_12h'] <= 2.84) |
                (df['vol_ln_stand_sum_36h'] <= -46.551) |
                (df['resistance_pos_d_sum_6h'] >= 19.425)
            )
        ) |
        (
            (df['delta_d_rel_sum_36h'] <= -0.486022) &
            (
                (df['delta_pos_norm_sum_6h'] <= 5.726) |
                (df['resistance_pos_d_sum_6h'] <= -17.587) |
                (df['del_price_norm_sum_24h'] >= 12.461) |
                (df['vol_ln_stand_sum_12h'] >= 27.5) |
                (df['delta_d_rel_sum_12h'] >= 0.173) |
                (df['delta_d_rel_sum_36h'] >= -0.535)
            )
        )
    )

    trim_subset2 = ~(
        (df['resistance_neg_sum_36h'] > -4.198756) &
        (
            (df['sentiment_sum_2h'] <= -28.534) |
            (df['delta_pos_norm_sum_12h'] <= 2.235)
        )
    )

    trigger = (
        no_nan_in_row &
        (
            cond3 |
            (
                cond4 & (df['low_d'] < min_low_last) &
                (
                    ((df['delta_d_norm'] <= -1.7) & (df['vol_d_ln_stand'] >= 1.7)) | (df['vol_d_ln_stand'] >= 2.5)
                )
            )
        ) & trim_30min & trim_5min & trim_additional & trim_subset1 & trim_subset2
    )

    # lag_for_signal_h = 0.5
    # trigger = []
    # last_true_time = None
    # for idx, row in df.iterrows():
    #     trigger.append(False)
    #     if trigger_short[idx]:
    #         if last_true_time is None or (idx - last_true_time) >= pd.Timedelta(hours=lag_for_signal_h):
    #             trigger[-1] = True
    #             last_true_time = idx

    if only_last_row:
        return trigger.iloc[-1]
    else:
        new_attr = 'trigger_long'
        if new_attr in df_initial.columns:
            df_initial = df_initial.drop(new_attr, axis=1)

        df_initial = pd.concat([df_initial, trigger.rename(new_attr)], axis=1)
        # df_initial[new_attr] = trigger
        return df_initial


def calc_all_indicators(
    df, window_roll_norm_h, delta_roll_sum_h, del_price_roll_sum_h,
    time_step_sec, delta_price_distr_window_h, window_liq_h=None,
    filename_delta_price_ind=None
):
    logging.info(
        f"\ncalc_all_indicators() for time_step_sec={time_step_sec} is running..\n\n"
    )
    df = calc_main_indicators(
        df,
        window_roll_norm_h,
        delta_roll_sum_h,
        del_price_roll_sum_h,
        time_step_sec,
        window_liq_h
    )

    df = calc_delta_price_indicators(
        df,
        delta_price_distr_window_h,
        window_roll_norm_h,
        delta_roll_sum_h,
        time_step_sec,
        filename=filename_delta_price_ind
    )

    # df = ema_calc(
    #     df,
    #     list_for_EMA,
    #     ema_lengths_h,
    #     time_step_sec
    # )

    # df = trigger_long_calc(df)
    # df = trigger_short_calc(df)

    return df


def calc_all_indicators_last_row(
    df, window_roll_norm_h, delta_roll_sum_h, del_price_roll_sum_h,
    time_step_sec, delta_price_distr_window_h, rolling_sum_atts,
    window_liq_h
):
    logging.info(
        f"\ncalc_all_indicators_last_row() for time_step_sec={time_step_sec} is running..\n\n"
    )
    df = calc_main_indicators_last_row(
        df,
        window_roll_norm_h,
        delta_roll_sum_h,
        del_price_roll_sum_h,
        time_step_sec,
        window_liq_h
    )

    df = calc_delta_price_indicators_last_row(
        df,
        delta_price_distr_window_h,
        delta_roll_sum_h
    )

    df = rolling_sum_last_row(
        df,
        rolling_sum_atts,
        delta_roll_sum_h,
        time_step_sec
    )

    # df = ema_calc_last_row(
    #     df,
    #     list_for_EMA,
    #     ema_lengths_h,
    #     time_step_sec
    # )

    return df


def check_new_trade(df):
    if trigger_long_calc(df, only_last_row=True):
        return 'long'
    elif trigger_short_calc(df, only_last_row=True):
        return 'short'
    else:
        return None
