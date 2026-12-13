from binance.client import Client
import os

client1 = Client(os.environ.get('bk_1'), os.environ.get('bs_1'))  # мой акк
client2 = Client(os.environ.get('bk_2'), os.environ.get('bs_2'))  # client_2 (мой субакк)

orders_id_client1 = ['<ORDER_ID>']  # PLACEHOLDER (sanitised)
orders_id_client2 = ['<ORDER_ID>']  # PLACEHOLDER (sanitised)

clients = [client1, client2]
orders = [orders_id_client1, orders_id_client2]

symbol = 'BTCUSDT'

for index, client in enumerate(clients):
    print(f"\nInfo for client {index + 1}:\n")
    for ord_id in orders[index]:
        updated_trade = client.futures_get_order(symbol=symbol, orderId=ord_id)
        print(updated_trade)
