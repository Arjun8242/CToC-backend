import pytest

from app.orders.rules import calculate_total
from app.orders.schemas import ItemInput


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ([(2, 79_900), (1, 149_900)], 309_700),
        ([(1, 1)], 1),
        ([(1_000, 100_000_000)] * 100, 10_000_000_000_000),
    ],
    ids=["sample", "one-paisa", "maximum-basket"],
)
def test_e01_calculate_total(lines, expected):
    items = [
        ItemInput(product="Demo item", quantity=quantity, unit_price_paise=price)
        for quantity, price in lines
    ]
    assert calculate_total(items) == expected
