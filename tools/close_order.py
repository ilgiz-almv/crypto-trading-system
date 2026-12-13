from binance.client import Client
import os

client1 = Client(os.environ.get('bk_1'), os.environ.get('bs_1'))  # мой акк
client2 = Client(os.environ.get('bk_2'), os.environ.get('bs_2'))  # client_2 (мой субакк)

clients = [client1, client2]
quantity = [0.001, 0.001]  # PLACEHOLDER (sanitised): original position sizes removed

symbol = 'BTCUSDT'
trade_dir = 'short'


if trade_dir == 'long':
    side = 'BUY'
    side_opposite = 'SELL'
    positionSide = 'LONG'
elif trade_dir == 'short':
    side = 'SELL'
    side_opposite = 'BUY'
    positionSide = 'SHORT'

for index, client in enumerate(clients):
    print(f"\nInfo for client {index + 1}:\n")

    market_order = client.futures_create_order(
        symbol=symbol,
        side=side_opposite,  # 'BUY' / 'SELL'
        positionSide=positionSide,  # 'LONG' / 'SHORT'
        type=client.FUTURE_ORDER_TYPE_MARKET,
        quantity=quantity[index]
    )
    print(market_order)
