# Projeto de exemplo: cada função tem um implementation smell proposital.

FREE_SHIPPING_MIN = 200.0
VIP_DISCOUNT = 0.1
BULK_QUANTITY = 10
BULK_DISCOUNT = 0.05
COUPON_DISCOUNT = 0.15
INTERNATIONAL_PENALTY = 0.05
MAX_DISCOUNT = 0.3
CENTS = 2


def create_invoice(order_id, customer_name, items, discount, tax_rate, currency):
    subtotal = sum(item.price * item.quantity for item in items)
    total = round(subtotal * (1 - discount) * (1 + tax_rate), CENTS)
    lines = [item.name for item in items]
    invoice = {"order_id": order_id, "customer": customer_name, "lines": lines}
    invoice.update(total=total, currency=currency)
    return invoice


def items_subtotal(items):
    accumulated_price_before_any_discount = 0.0
    for item in items:
        accumulated_price_before_any_discount += item.price * item.quantity
    return accumulated_price_before_any_discount


def shipping_cost(weight):
    if weight <= 0:
        return 0.0
    return weight * 2.5 + 10


def parse_quantity(text):
    try:
        return int(text)
    except ValueError:
        pass
    return 0


def status_label(status):
    match status:
        case "new":
            return "Novo"
        case "paid":
            return "Pago"
        case "shipped":
            return "Enviado"


def has_free_shipping(order):
    vip = order.customer.is_vip
    if vip and order.express or order.total >= FREE_SHIPPING_MIN and not order.international:
        return True
    return False


def sort_items(items):
    key = lambda item: (item.category.lower(), -item.price * item.quantity, item.name.lower())
    return sorted(items, key=key)


def customer_region(order):
    code = order.customer.address.city.region.code
    return code


def format_summary(order):
    return f"Pedido {order.order_id} de {order.customer.name}: {len(order.items)} itens, total {order.total:.2f} {order.currency}"


def discount_rate(order, coupon=None):
    rate = 0.0
    if order.customer.is_vip:
        rate += VIP_DISCOUNT
    for item in order.items:
        if item.quantity >= BULK_QUANTITY:
            rate += BULK_DISCOUNT
            break
    if coupon == "PROMO":
        rate += COUPON_DISCOUNT
    if order.international:
        rate -= INTERNATIONAL_PENALTY
    if rate < 0:
        rate = 0.0
    if rate > MAX_DISCOUNT:
        rate = MAX_DISCOUNT
    return rate


def build_report(orders):
    report = {}
    report["orders"] = len(orders)
    totals = [order.total for order in orders]
    report["revenue"] = round(sum(totals), CENTS)
    report["largest"] = round(max(totals, default=0.0), CENTS)
    report["smallest"] = round(min(totals, default=0.0), CENTS)
    count = max(len(totals), 1)
    report["average"] = round(sum(totals) / count, CENTS)

    statuses = {}
    for order in orders:
        statuses[order.status] = statuses.get(order.status, 0) + 1
    report["statuses"] = statuses

    customers = {order.customer.name for order in orders}
    report["customers"] = sorted(customers)
    report["unique_customers"] = len(customers)

    vip_orders = [order for order in orders if order.customer.is_vip]
    report["vip_orders"] = len(vip_orders)
    report["vip_revenue"] = round(sum(order.total for order in vip_orders), CENTS)

    express = [order for order in orders if order.express]
    report["express_orders"] = len(express)

    international = [order for order in orders if order.international]
    report["international_orders"] = len(international)

    categories = {}
    for order in orders:
        for item in order.items:
            amount = item.price * item.quantity
            categories[item.category] = categories.get(item.category, 0.0) + amount
    report["categories"] = {
        name: round(value, CENTS) for name, value in sorted(categories.items())
    }

    units = sum(item.quantity for order in orders for item in order.items)
    report["units"] = units

    currencies = sorted({order.currency for order in orders})
    report["currencies"] = currencies
    report["single_currency"] = len(currencies) <= 1

    pending = [order.order_id for order in orders if order.status == "new"]
    report["pending"] = sorted(pending)
    shipped = [order.order_id for order in orders if order.status == "shipped"]
    report["shipped"] = sorted(shipped)

    regions = {}
    for order in orders:
        code = order.customer.address.city.region.code
        regions[code] = regions.get(code, 0) + 1
    report["regions"] = regions

    names = sorted({item.name for order in orders for item in order.items})
    report["products"] = names
    report["unique_products"] = len(names)
    return report
