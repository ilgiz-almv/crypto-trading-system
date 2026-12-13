from binance.client import Client
from trade_features_func import amount_per_trade
import os


LEVERAGE_MULT = 3

PRICE_PRECISION = {
    'BTCUSDT': 1,
    'ETHUSDT': 2
}

AMOUNT_PRECISION = {
    'BTCUSDT': 3,
    'ETHUSDT': 3
}

usdt_per_trade = 10  # PLACEHOLDER (sanitised): original risk amount in USDT removed
symbol = 'BTCUSDT'
trade_dir = 'short'
limit_price = None

stop_price_initial = 71601
stop_pct = 0.6

tp_price1 = None
tp_price2 = None


def num_to_str(amount, precision):
    return "{:0.0{}f}".format(amount, precision)


def time_resync():
    os.system("net stop w32time")
    os.system("w32tm /unregister")
    os.system("w32tm /register")
    os.system("net start w32time")
    os.system("w32tm /resync")


def get_stop_price(price_precision, stop_price=None, entry_price=None, dir=None, stop_pct=0.5):
    if stop_price is None:
        if entry_price is None:
            raise ValueError("entry_price must be specified!")
        if dir is None:
            raise ValueError("dir must be specified")
        if dir.lower() == 'long':
            stop_price = entry_price * (100 - stop_pct) / 100
        elif dir.lower() == 'short':
            stop_price = entry_price * (100 + stop_pct) / 100
        else:
            raise ValueError("dir must be either 'long' or 'short'")
    return float(round(stop_price, price_precision))


def get_cur_price(client, symbol, price_precision):
    ticker = client.futures_symbol_ticker(symbol=symbol)
    print(f"Current price of {symbol} perpetual futures:", ticker['price'])
    return round(float(ticker['price']), price_precision)


def change_leverage(client, symbol, leverage):
    leverage_info = client.futures_change_leverage(symbol=symbol, leverage=leverage)
    print(leverage_info)


# time_resync()
client = Client(os.environ.get('bk_1'), os.environ.get('bs_1'))  # мой акк

price_precision = PRICE_PRECISION.get(symbol)
if price_precision is None:
    raise ValueError(f"Price precision not found for symbol {symbol}")
amount_precision = AMOUNT_PRECISION.get(symbol)
if amount_precision is None:
    raise ValueError(f"Amount precision not found for symbol {symbol}")
print(f"Price precision for {symbol}: {price_precision}")
print(f"Amount precision for {symbol}: {amount_precision}")

if trade_dir == 'long':
    side = 'BUY'
    side_opposite = 'SELL'
    positionSide = 'LONG'
elif trade_dir == 'short':
    side = 'SELL'
    side_opposite = 'BUY'
    positionSide = 'SHORT'


if limit_price:
    entry_price = float(round(limit_price, price_precision))
else:
    entry_price = get_cur_price(client, symbol, price_precision)

stop_price = get_stop_price(price_precision, stop_price_initial, entry_price, trade_dir, stop_pct)

quantity = amount_per_trade(trade_dir, entry_price, abs(entry_price-stop_price), usdt_per_trade, amount_precision)

leverage = int(entry_price * quantity / (usdt_per_trade * LEVERAGE_MULT))
print("Calculated leverage: ", leverage)
if leverage < 1:
    print("Leverage is less than 1, so leverage=1 will be used")
    leverage = 1
elif leverage > 100:
    print("Leverage is above than 100, so leverage=100 will be used")
    leverage = 100
change_leverage(client, symbol, leverage)

if limit_price:
    limit_order = client.futures_create_order(
        symbol=symbol,
        side=side,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_LIMIT,
        timeInForce='GTC',
        quantity=num_to_str(quantity, amount_precision),
        price=num_to_str(limit_price, price_precision)
    )
    print(limit_order)
else:
    market_order = client.futures_create_order(
        symbol=symbol,
        side=side,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_MARKET,
        quantity=num_to_str(quantity, amount_precision)
    )
    print(market_order)

stop_order = client.futures_create_order(
    symbol=symbol,
    side=side_opposite,  # 'BUY' / 'SELL'
    positionSide=positionSide,  # 'LONG' / 'SHORT'
    type=client.FUTURE_ORDER_TYPE_STOP_MARKET,
    quantity=num_to_str(quantity, amount_precision),
    stopPrice=num_to_str(stop_price, price_precision)
)
print(stop_order)

if tp_price1 and tp_price2:
    quantity1 = round(quantity/2, amount_precision)
    quantity2 = quantity-quantity1

    tp_order1 = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_TAKE_PROFIT_MARKET,
        timeInForce='GTC',
        quantity=num_to_str(quantity1, amount_precision),
        stopPrice=num_to_str(tp_price1, price_precision)
    )
    print(tp_order1)

    tp_order2 = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_TAKE_PROFIT_MARKET,
        timeInForce='GTC',
        quantity=num_to_str(quantity2, amount_precision),
        stopPrice=num_to_str(tp_price2, price_precision)
    )
    print(tp_order2)
elif tp_price1:
    tp_order1 = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_TAKE_PROFIT_MARKET,
        timeInForce='GTC',
        quantity=num_to_str(quantity, amount_precision),
        stopPrice=num_to_str(tp_price1, price_precision)
    )
    print(tp_order1)
