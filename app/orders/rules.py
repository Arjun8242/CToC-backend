from collections.abc import Iterable

from app.orders.schemas import ItemInput


def calculate_total(items: Iterable[ItemInput]) -> int:
    return sum(item.quantity * item.unit_price_paise for item in items)
