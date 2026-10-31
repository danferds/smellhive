import pytest

from orders.models import Item
from orders.service import (
    build_report,
    create_invoice,
    customer_region,
    discount_rate,
    format_summary,
    has_free_shipping,
    items_subtotal,
    parse_quantity,
    shipping_cost,
    sort_items,
    status_label,
)
from tests.factories import make_customer, make_order


def test_create_invoice():
    items = [Item("caneta", "papelaria", 10.0, 2)]
    invoice = create_invoice("P1", "Ana", items, 0.1, 0.2, "BRL")
    assert invoice == {
        "order_id": "P1",
        "customer": "Ana",
        "lines": ["caneta"],
        "total": 21.6,
        "currency": "BRL",
    }


def test_items_subtotal():
    assert items_subtotal(make_order().items) == 30.0
    assert items_subtotal([]) == 0.0


@pytest.mark.parametrize(("weight", "expected"), [(0, 0.0), (-1, 0.0), (2, 15.0)])
def test_shipping_cost(weight, expected):
    assert shipping_cost(weight) == expected


@pytest.mark.parametrize(("text", "expected"), [("3", 3), (" 7 ", 7), ("x", 0)])
def test_parse_quantity(text, expected):
    assert parse_quantity(text) == expected


def test_status_label():
    assert status_label("new") == "Novo"
    assert status_label("paid") == "Pago"
    assert status_label("shipped") == "Enviado"
    assert status_label("lost") is None


def test_has_free_shipping():
    big = [Item("monitor", "eletronicos", 900.0)]
    assert has_free_shipping(make_order(items=big))
    assert not has_free_shipping(make_order(items=big, international=True))
    assert not has_free_shipping(make_order())
    vip = make_customer(is_vip=True)
    assert has_free_shipping(make_order(customer=vip, express=True))
    assert not has_free_shipping(make_order(customer=vip))


def test_sort_items():
    items = [
        Item("b", "Livros", 10.0),
        Item("a", "livros", 10.0),
        Item("c", "livros", 30.0),
        Item("d", "Arte", 1.0),
    ]
    assert [item.name for item in sort_items(items)] == ["d", "c", "a", "b"]


def test_customer_region():
    assert customer_region(make_order(customer=make_customer(region="NE"))) == "NE"


def test_format_summary():
    expected = "Pedido P1 de Ana: 2 itens, total 30.00 BRL"
    assert format_summary(make_order()) == expected


def test_discount_rate():
    assert discount_rate(make_order()) == 0.0
    vip = make_customer(is_vip=True)
    assert discount_rate(make_order(customer=vip)) == pytest.approx(0.1)
    bulk = [Item("clipe", "papelaria", 0.1, 10)]
    assert discount_rate(make_order(items=bulk), "PROMO") == pytest.approx(0.2)
    assert discount_rate(make_order(international=True)) == 0.0
    everything = make_order(customer=vip, items=bulk)
    assert discount_rate(everything, "PROMO") == pytest.approx(0.3)


def test_build_report():
    orders = [
        make_order("P1"),
        make_order("P2", customer=make_customer("Bia", is_vip=True), status="shipped"),
        make_order("P3", items=[Item("tinta", "arte", 5.0, 2)], express=True),
    ]
    report = build_report(orders)
    assert report["orders"] == 3
    assert report["revenue"] == 70.0
    assert report["largest"] == 30.0
    assert report["smallest"] == 10.0
    assert report["average"] == 23.33
    assert report["statuses"] == {"new": 2, "shipped": 1}
    assert report["customers"] == ["Ana", "Bia"]
    assert report["unique_customers"] == 2
    assert report["vip_orders"] == 1
    assert report["vip_revenue"] == 30.0
    assert report["express_orders"] == 1
    assert report["international_orders"] == 0
    assert report["categories"] == {"arte": 10.0, "papelaria": 60.0}
    assert report["units"] == 12
    assert report["currencies"] == ["BRL"]
    assert report["single_currency"] is True
    assert report["pending"] == ["P1", "P3"]
    assert report["shipped"] == ["P2"]
    assert report["regions"] == {"SE": 3}
    assert report["products"] == ["caderno", "caneta", "tinta"]
    assert report["unique_products"] == 3


def test_build_report_empty():
    report = build_report([])
    assert report["orders"] == 0
    assert report["average"] == 0.0
    assert report["single_currency"] is True
