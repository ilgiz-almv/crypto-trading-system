import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
import pandas as pd
import numpy as np


sns.set_style("whitegrid")
UPPER_QUANTILE = 0.97
LOWER_QUANTILE = 0.03
Y_TICKS_STEP_DEFAULT = 6


class IndexCounter:
    def __init__(self, start=0):
        self.i = start

    def i_next(self):
        self.i += 1
        return self.i

    def i_curr(self):
        return self.i

    def reset(self):
        self.i = 0


def get_font_size(text):
    length = len(text)
    if length <= 14:
        return 10
    elif length <= 18:
        return 9
    elif length <= 22:
        return 8
    else:
        return 7


def calculate_quarterly_dates(df, shift_back_days=18):
    quarter_months = [3, 6, 9, 12]  # March, June, September, December

    # Initialize the list of dates
    dates = []

    # Generate the last Friday for each quarter month within the DataFrame's time range
    for quarter_month in quarter_months:
        # Calculate the last Friday of the quarter month for each year in the DataFrame's index
        for year in range(df.index.year.min(), df.index.year.max() + 1):
            # Calculate the last day of the quarter month
            last_day = pd.Timestamp(year, quarter_month, 1) + pd.offsets.MonthEnd(0)

            # If the last day is a Friday, use it; otherwise, find the previous Friday
            if last_day.weekday() == 4:  # 4 indicates Friday
                last_friday = last_day
            else:
                last_friday = last_day - pd.offsets.Week(weekday=4)

            # Subtract 14 days from the last Friday
            target_day = last_friday - pd.Timedelta(days=shift_back_days)

            # Check if the target day falls within the DataFrame's index range
            if target_day in df.index:
                dates.append(target_day)

    return pd.Series(dates)


def plot_vertical_lines(ax, dates):
    for date in dates:
        ax.axvline(x=date, color='black', linestyle='--', lw=1, alpha=0.35)


def setup_x_axis(ax, start_date_obj, end_date_obj, t_freq):
    # Установка диапазона дат на оси X

    ax.set_xlim(start_date_obj, end_date_obj)

    date_range = pd.date_range(start_date_obj, end_date_obj, freq=t_freq)

    # Установка тиков на оси X
    ax.set_xticks(date_range)

    # Форматирование меток оси X
    if t_freq[-1] == 'D':
        date_format = '%d.%m.%y'
    else:
        date_format = '%d.%m.%y %H:%M'

    ax.xaxis.set_major_formatter(mdates.DateFormatter(date_format))

    # Поворот меток на оси X для лучшей читаемости
    ax.tick_params(axis='x', rotation=90)

    plt.xticks(rotation=90)


def draw_trade_info(ax, trade_info, with_sl_tp=False, linewidth_=0.6, alpha_=0.8):
    if with_sl_tp:
        ax.axhline(y=trade_info['sl_price'], color='red', linestyle='-', linewidth=linewidth_, alpha=alpha_)
        ax.axhline(y=trade_info['tp_price'], color='green', linestyle='-', linewidth=linewidth_, alpha=alpha_)

    ax.axvline(x=trade_info['t_entry'], color='black', linestyle='--', linewidth=linewidth_, alpha=alpha_)
    if trade_info['reason_exit'] == 'stop_loss':
        ax.axvline(x=trade_info['t_exit'], color='red', linestyle='--', linewidth=linewidth_, alpha=alpha_)
    elif trade_info['reason_exit'] == 'take_profit':
        ax.axvline(x=trade_info['t_exit'], color='green', linestyle='--', linewidth=linewidth_, alpha=alpha_)
    else:
        ax.axvline(x=trade_info['t_exit'], color='brown', linestyle='--', linewidth=linewidth_, alpha=alpha_)


def adjust_limits(y_min, y_max, max_ticks=10):
    # Нахождение порядка величины максимального значения
    magnitude = 10 ** np.floor(np.log10(max(abs(y_min), abs(y_max))))
    step = 5 * magnitude
    # Округление пределов
    round_base = magnitude / 10
    y_min_rounded = np.floor(y_min / round_base) * round_base
    y_max_rounded = np.ceil(y_max / round_base) * round_base

    step_candidates = [magnitude * k for k in [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 2.5]]

    for step_i in step_candidates:
        if (y_max_rounded - y_min_rounded) / step_i <= max_ticks:
            step = step_i
            break

    # Корректировка min и max для включения всех тиков
    y_min_rounded = np.floor(y_min / step) * step
    y_max_rounded = np.ceil(y_max / step) * step

    return y_min_rounded, y_max_rounded, step


def draw_line(
    ax, df, str_name, trade_info=None,
    y_min=None, y_max=None, df_bound=None,
    line_color='grey', linewidth_=0.3,
    sep_line=None, color_pos=None, color_neg=None
):
    font_s = get_font_size(str_name)

    if (y_min is None) and (y_max is None) and (df_bound is None):
        y_min, y_max, yticks_step = adjust_limits(df[str_name].min(), df[str_name].max())
    elif (y_min is None) and (y_max is None):
        y_min, y_max, yticks_step = adjust_limits(
            df_bound[str_name].quantile(LOWER_QUANTILE), df_bound[str_name].quantile(UPPER_QUANTILE)
        )
    else:
        yticks_step = (y_max-y_min) / Y_TICKS_STEP_DEFAULT

    ax.set_ylim(y_min, y_max)
    ax.set_yticks(np.arange(y_min, y_max + yticks_step, yticks_step))
    ax.set_ylabel(str_name, fontsize=font_s)

#     if quarterly_dates is not None:
#         plot_vertical_lines(ax, quarterly_dates)

    if trade_info is not None:
        draw_trade_info(ax, trade_info)

    ax.step(df.index, df[str_name], color=line_color, where='mid', linewidth=linewidth_)

    if sep_line is not None:
        ax.axhline(sep_line, color='grey', linestyle='--', linewidth=1)
        if (color_pos is not None) and (color_neg is not None):
            ax.fill_between(
                df.index, df[str_name], 0, where=(df[str_name] > sep_line), step='mid', facecolor=color_pos, alpha=0.4
            )
            ax.fill_between(
                df.index, df[str_name], 0, where=(df[str_name] <= sep_line), step='mid', facecolor=color_neg, alpha=0.4
            )

    # att_ema = f'{str_name}_EMA_24'
    # if att_ema in df.columns:
    #     ax.step(df.index, df[att_ema], color='gray', where='mid', linewidth=1, alpha=1, linestyle='--')


def draw_price(ax, df, time_step_sec, trade_info=None, linewidth_=0.5, futures_price=True):
    if futures_price:
        high_price = 'high_d'
        low_price = 'low_d'
        close_price = 'close_d'
    else:
        high_price = 'high'
        low_price = 'low'
        close_price = 'close'

    if time_step_sec == 300:
        t_freq = '6H'
    else:
        t_freq = '1D'

    setup_x_axis(ax, df.index.min(), df.index.max(), t_freq)

    if trade_info is not None:
        max_price = max(df[high_price].max(), trade_info['sl_price'], trade_info['tp_price'])
        min_price = min(df[low_price].min(), trade_info['sl_price'], trade_info['tp_price'])
        draw_trade_info(ax, trade_info, with_sl_tp=True)
    else:
        max_price = df[high_price].max()
        min_price = df[low_price].min()

#     ax.plot(df.index, df['close_d_SMA_100'], color='brown', linewidth=linewidth_)
#     ax.plot(df.index, df['close_d_SMA_50'], color='rosybrown', linewidth=linewidth_)
#     ax.plot(df.index, df['VWAP'], color='darkgreen', linewidth=linewidth_)

    ax.step(df.index, df[close_price], color='blue', where='mid', linewidth=linewidth_)
    ax.step(df.index, df[high_price], color='dimgray', where='mid', linewidth=linewidth_)
    ax.step(df.index, df[low_price], color='dimgray', where='mid', linewidth=linewidth_)

    ax.set_ylabel(close_price, fontsize=get_font_size(close_price))
    y_min, y_max, yticks_step = adjust_limits(min_price, max_price)
    ax.set_yticks(np.arange(y_min, y_max + yticks_step, yticks_step))
    ax.set_ylim(y_min, y_max)


def draw_bar(
    ax, df, time_step_sec, str_name, trade_info=None,
    y_min=None, y_max=None, df_bound=None,
    sep_line=0, bar_color_pos='green', bar_color_neg=None
):

    font_s = get_font_size(str_name)
    width_in_days = 0.7 * time_step_sec / (24 * 60 * 60)

    if (y_min is None) and (y_max is None) and (df_bound is None):
        y_min, y_max, yticks_step = adjust_limits(df[str_name].min(), df[str_name].max())
    elif (y_min is None) and (y_max is None):
        y_min, y_max, yticks_step = adjust_limits(
            df_bound[str_name].quantile(LOWER_QUANTILE), df_bound[str_name].quantile(UPPER_QUANTILE)
        )
    else:
        yticks_step = Y_TICKS_STEP_DEFAULT

    ax.set_yticks(np.arange(y_min, y_max + yticks_step, yticks_step))
    ax.set_ylim(y_min, y_max)
    ax.set_ylabel(str_name, fontsize=font_s)

    if trade_info:
        draw_trade_info(ax, trade_info)

    if bar_color_neg is not None:
        # ax.axhline(sep_line, color='grey', linestyle='--', linewidth=1)
        bar_colors = [bar_color_pos if value > sep_line else bar_color_neg for value in df[str_name]]
        ax.bar(df.index, df[str_name], color=bar_colors, width=width_in_days, linewidth=0)
    else:
        ax.bar(df.index, df[str_name], color=bar_color_pos, width=width_in_days, linewidth=0)
