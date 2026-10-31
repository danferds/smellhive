from orders.checkout import checkout
from tests.factories import make_order


def test_checkout_pays_shipping():
    invoice = checkout(make_order(), weight=2)
    assert invoice["total"] == 33.0
    assert invoice["shipping"] == 15.0
    assert invoice["summary"] == "Pedido P1 de Ana: 2 itens, total 30.00 BRL"


def test_checkout_with_coupon():
    invoice = checkout(make_order(), weight=2, coupon="PROMO")
    assert invoice["total"] == 28.05
