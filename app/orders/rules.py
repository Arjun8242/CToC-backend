from collections.abc import Iterable

from app.orders.schemas import ItemInput


def calculate_total(items: Iterable[ItemInput]) -> int:
    return sum(item.quantity * item.unit_price_paise for item in items)


ALLOWED_ACTIONS = {
    "PENDING": {"EDIT", "PAID", "CANCELLED"},
    "PAID": {"SHIPPED", "CANCELLED"},
    "SHIPPED": set[str](),
    "CANCELLED": {"CANCELLED"},
}


def can_apply(status: str, action: str) -> bool:
    return action in ALLOWED_ACTIONS[status]
