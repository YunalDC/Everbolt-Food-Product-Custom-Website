from decimal import Decimal, InvalidOperation
from .services import fetch_from_erp


def website_global_data(request):
    categories = fetch_from_erp("categories/", default=[])

    cart = request.session.get("cart", {})

    cart_count = 0
    cart_total = Decimal("0.00")

    for item in cart.values():
        try:
            quantity = int(item.get("quantity", 0))
        except (ValueError, TypeError):
            quantity = 0

        try:
            price = Decimal(str(item.get("price", "0.00")))
        except (InvalidOperation, TypeError):
            price = Decimal("0.00")

        cart_count += quantity
        cart_total += price * quantity

    return {
        "erp_categories": categories,
        "cart": cart,
        "cart_count": cart_count,
        "cart_total": cart_total,
    }