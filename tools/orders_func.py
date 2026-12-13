import os
import logging
import pandas as pd
from tabulate import tabulate
from binance.client import Client

log_filename = "trades_info/logfile_trades.log"
csv_filename = "trades_info/actual_trades.csv"

for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

logging.basicConfig(
    filename=log_filename, level=logging.INFO,
    format='%(asctime)s:%(levelname)s:%(message)s'
)

api_key = os.environ.get('bk_1')
api_secret = os.environ.get('bs_1')
client = Client(api_key, api_secret)


def check_csv():
    if os.path.exists(csv_filename):
        try:
            with open(csv_filename, 'r') as f:
                pass
            with open(csv_filename, 'a+', newline='') as f:
                pass
        except IOError:
            raise ValueError(f"Please close csv file {csv_filename}")


def num_to_str(amount, precision):
    # print(num_to_str(amount, 1))
    return "{:0.0{}f}".format(amount, precision)


def update_leverage(symbol, leverage):
    leverage_info = client.futures_change_leverage(symbol=symbol, leverage=leverage)

    logging.info(
        f"\n{tabulate([leverage_info], headers='keys', tablefmt='pipe')}\n\n"
    )


def save_balance_to_log(coin):
    account_balances = client.futures_account_balance()
    for balance_info in account_balances:
        if balance_info['asset'] == coin:
            balance = float(balance_info['balance'])
            break

    logging.info(
        f"\nBalance of {coin} = {round(balance,2)}\n\n"
    )


def get_precision(number):
    """
    Определяет точность (количество знаков после запятой) для числа float.
    """
    # Преобразование числа в строку
    number_str = str(number)

    # Проверка на наличие десятичной точки в числе
    if '.' in number_str:
        # Разделение числа на целую и дробную части
        decimal_part = number_str.split('.')[1]
        # Возвращаем длину дробной части, если число не оканчивается на .0
        if decimal_part != '0':
            return len(decimal_part)

    # Если дробной части нет или число оканчивается на .0, точность равна 0
    return 0


def open_orders(
    symbol, amount_per_trade, trade_dir, leverage,
    entry_price, sl_price, tp_price1, tp_price2,
    amount_precision=None, price_precision=None
):
    check_csv()
    logging.info(
        "\nOpen orders run..\n\n"
    )

    save_balance_to_log('USDT')
    update_leverage(symbol, leverage)

    if amount_precision is None:
        amount_precision = get_precision(amount_per_trade)
    if price_precision is None:
        price_precision = max(
            get_precision(entry_price), get_precision(sl_price), get_precision(tp_price1), get_precision(tp_price2)
        )

    if trade_dir.lower() == 'long':
        side = 'BUY'
        side_opposite = 'SELL'
        positionSide = 'LONG'
    elif trade_dir.lower() == 'short':
        side = 'SELL'
        side_opposite = 'BUY'
        positionSide = 'SHORT'

    logging.info(
        "\nCreating new orders..\n\n"
    )

    limit_order = client.futures_create_order(
        symbol=symbol,
        side=side,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_LIMIT,
        timeInForce='GTC',
        quantity=num_to_str(amount_per_trade, amount_precision),
        price=num_to_str(entry_price, price_precision)
    )
    logging.info(
        f"\n{tabulate([limit_order], headers='keys', tablefmt='pipe')}\n\n"
    )

    stop_order = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_STOP_MARKET,
        quantity=num_to_str(amount_per_trade, amount_precision),
        stopPrice=num_to_str(sl_price, price_precision)
    )
    logging.info(
        f"\n{tabulate([stop_order], headers='keys', tablefmt='pipe')}\n\n"
    )

    tp_quant1 = round(amount_per_trade/2, amount_precision)
    tp_quant2 = amount_per_trade - tp_quant1

    tp_order1 = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        # positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_LIMIT,
        timeInForce='GTC',
        quantity=num_to_str(tp_quant1, amount_precision),
        price=num_to_str(tp_price1, price_precision)
    )
    logging.info(
        f"\n{tabulate([tp_order1], headers='keys', tablefmt='pipe')}\n\n"
    )

    tp_order2 = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        # positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_LIMIT,
        timeInForce='GTC',
        quantity=num_to_str(tp_quant2, amount_precision),
        price=num_to_str(tp_price2, price_precision)
    )
    logging.info(
        f"\n{tabulate([tp_order2], headers='keys', tablefmt='pipe')}\n\n"
    )

    # Преобразование каждого ордера в DataFrame
    df_limit = pd.DataFrame([limit_order])
    df_stop = pd.DataFrame([stop_order])
    df_tp1 = pd.DataFrame([tp_order1])
    df_tp2 = pd.DataFrame([tp_order2])

    # Объединение всех DataFrame'ов в один
    new_data_df = pd.concat([df_limit, df_stop, df_tp1, df_tp2], ignore_index=True)

    # Проверка, существует ли файл
    if os.path.exists(csv_filename):
        # Чтение существующих данных
        existing_data_df = pd.read_csv(csv_filename, sep=';')

        # Объединение существующих данных с новыми
        combined_df = pd.concat([existing_data_df, new_data_df], ignore_index=True)
    else:
        # Если файл не существует, используйте только новые данные
        combined_df = new_data_df

    logging.info(
        "\nAt the moment actual trades are:\n\n"
    )
    # Сохранение объединенного DataFrame в CSV
    combined_df.to_csv(csv_filename, sep=';', index=False)
    logging.info(
        f"\n{tabulate(combined_df, headers='keys', tablefmt='pipe')}\n\n"
    )


def update_orders_info():
    check_csv()
    logging.info("\nUpdate orders run..\n\n")

    save_balance_to_log('USDT')

    if os.path.exists(csv_filename):
        actual_trades = pd.read_csv(csv_filename, sep=';')
        logging.info(
            f"\nActual trades before update:\n"
            f"\n{tabulate(actual_trades, headers='keys', tablefmt='pipe')}\n\n"
        )
        updated_trades_df = pd.DataFrame()

        for index, cur_trade in actual_trades.iterrows():
            updated_trade = client.futures_get_order(symbol=cur_trade['symbol'], orderId=cur_trade['orderId'])
            updated_trade_df = pd.DataFrame([updated_trade])
            updated_trades_df = pd.concat([updated_trades_df, updated_trade_df], ignore_index=True)

        if not updated_trades_df.empty:
            logging.info(
                f"\nActual trades after update:\n"
                f"\n{tabulate(updated_trades_df, headers='keys', tablefmt='pipe')}\n\n"
            )
            updated_trades_df.to_csv(csv_filename, sep=';', index=False)
    else:
        logging.warning(f"It is impossible to update information on current trades, {csv_filename} not found!")


def change_order(
    old_order_id, symbol, new_price, new_amount, new_order_type,
    amount_precision=None, price_precision=None
):
    check_csv()
    cur_trade = client.futures_get_order(symbol=symbol, orderId=old_order_id)
    logging.info(
        f"\nCurrent trade before change:\n"
        f"\n{tabulate([cur_trade], headers='keys', tablefmt='pipe')}\n\n"
    )
    if cur_trade['status'] != 'CANCELED':
        cur_trade = client.futures_cancel_order(symbol=symbol, orderId=old_order_id)
        logging.info(
            f"\nThe trade after cancellation:\n"
            f"\n{tabulate([cur_trade], headers='keys', tablefmt='pipe')}\n\n"
        )
    else:
        logging.info(
            f"\nThe order {cur_trade['orderId']} has already canceled!\n\n"
        )

    side = cur_trade['side']

    if amount_precision is None:
        amount_precision = get_precision(new_amount)
    if price_precision is None:
        price_precision = get_precision(new_price)

    logging.info(
        "\nCreating new order..\n"
    )
    if new_order_type in ['STOP_MARKET', 'TAKE_PROFIT_MARKET']:
        new_order = client.futures_create_order(
            symbol=symbol,
            side=side,  # 'BUY' / 'SELL'
            # positionSide=positionSide,  # 'LONG' / 'SHORT'
            type=new_order_type,
            quantity=num_to_str(new_amount, amount_precision),
            stopPrice=num_to_str(new_price, price_precision)
        )
    else:
        new_order = client.futures_create_order(
            symbol=symbol,
            side=side,  # 'BUY' / 'SELL'
            # positionSide=positionSide,  # 'LONG' / 'SHORT'
            type=client.FUTURE_ORDER_TYPE_LIMIT,
            timeInForce='GTC',
            quantity=num_to_str(new_amount, amount_precision),
            price=num_to_str(new_price, price_precision)
        )
    logging.info(
        f"\n{tabulate([new_order], headers='keys', tablefmt='pipe')}\n\n"
    )

    df_new_order = pd.DataFrame([new_order])

    # Проверка, существует ли файл
    if os.path.exists(csv_filename):
        # Чтение существующих данных
        existing_data_df = pd.read_csv(csv_filename, sep=';')

        # Объединение существующих данных с новыми
        combined_df = pd.concat([existing_data_df, df_new_order], ignore_index=True)
    else:
        # Если файл не существует, используйте только новые данные
        combined_df = df_new_order

    # Сохранение объединенного DataFrame в CSV
    combined_df.to_csv(csv_filename, sep=';', index=False)

    update_orders_info()


def close_order(symbol, amount, side, amount_precision=None):
    check_csv()
    logging.info(
        "\nMarket order run..\n\n"
    )

    save_balance_to_log('USDT')

    logging.info(
        "\nCreating new market order..\n\n"
    )

    if amount_precision is None:
        amount_precision = get_precision(amount)

    market_order = client.futures_create_order(
        symbol=symbol,
        side=side,  # 'BUY' / 'SELL'
        # positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_MARKET,
        quantity=num_to_str(amount, amount_precision)
    )

    logging.info(
        f"\n{tabulate([market_order], headers='keys', tablefmt='pipe')}\n\n"
    )

    df_new_order = pd.DataFrame([market_order])

    # Проверка, существует ли файл
    if os.path.exists(csv_filename):
        # Чтение существующих данных
        existing_data_df = pd.read_csv(csv_filename, sep=';')

        # Объединение существующих данных с новыми
        combined_df = pd.concat([existing_data_df, df_new_order], ignore_index=True)
    else:
        # Если файл не существует, используйте только новые данные
        combined_df = df_new_order

    # Сохранение объединенного DataFrame в CSV
    combined_df.to_csv(csv_filename, sep=';', index=False)

    update_orders_info()
    save_balance_to_log('USDT')
