from orders.service import (
    create_invoice,
    discount_rate,
    format_summary,
    has_free_shipping,
    shipping_cost,
)

TAX_RATE = 0.1


def checkout(order, weight, coupon=None):
    discount = discount_rate(order, coupon)
    invoice = create_invoice(
        order.order_id,
        order.customer.name,
        order.items,
        discount,
        TAX_RATE,
        order.currency,
    )
    invoice["shipping"] = 0.0 if has_free_shipping(order) else shipping_cost(weight)
    invoice["summary"] = format_summary(order)
    return invoice
