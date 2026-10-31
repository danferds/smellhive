from shop import inventory


def test_stock_value():
    assert inventory.stock_value([(2, 5), (1, 10)]) == 20
