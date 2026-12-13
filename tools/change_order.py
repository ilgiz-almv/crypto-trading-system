from orders_func import change_order

symbol = 'XRPUSDT'
old_order_id = '<ORDER_ID>'  # PLACEHOLDER (sanitised)
new_amount = 100  # PLACEHOLDER (sanitised): original order size removed
new_price = 0.533
new_order_type = 'LIMIT'
# STOP_MARKET
# LIMIT
# TAKE_PROFIT_MARKET

change_order(old_order_id, symbol, new_price, new_amount, new_order_type)
