from binance.client import Client
import os

client1 = Client(os.environ.get('bk_1'), os.environ.get('bs_1'))  # мой акк
client2 = Client(os.environ.get('bk_2'), os.environ.get('bs_2'))  # client_2 (мой субакк)

clients = [client1, client2]

# order_lists = ['<ORDER_ID>', '<ORDER_ID>', '<ORDER_ID>', '<ORDER_ID>']  # PLACEHOLDER (sanitised)
# symbol = 'ATOMUSDT'
# for order_id in order_lists:
#     client.futures_cancel_order(symbol=symbol, orderId=order_id)

for client in clients:
    open_orders = client.futures_get_open_orders()

    for item in open_orders:
        order = client.futures_cancel_order(symbol=item['symbol'], orderId=item['orderId'])
        print(order)
        print('\n\n')
