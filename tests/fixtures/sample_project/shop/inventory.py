from shop.pricing import total


def stock_value(items):
    return total([qty * price for qty, price in items])
