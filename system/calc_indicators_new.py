# import os
import pandas as pd
# import numpy as np
# import pandas_ta as ta
# import logging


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
