from orders.models import Address, City, Customer, Item, Order, Region


def make_customer(name="Ana", is_vip=False, region="SE"):
    city = City("Campinas", Region(region, "Sudeste"))
    return Customer(name, Address("Rua A, 10", city), is_vip)


def make_order(order_id="P1", items=None, **kwargs):
    customer = kwargs.pop("customer", None) or make_customer()
    if items is None:
        items = [Item("caneta", "papelaria", 2.5, 4), Item("caderno", "papelaria", 20.0)]
    return Order(order_id, customer, items, **kwargs)
