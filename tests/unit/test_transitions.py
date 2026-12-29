import pytest

from app.orders.rules import can_apply


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("PENDING", [True, True, False, True]),
        ("PAID", [False, False, True, True]),
        ("SHIPPED", [False, False, False, False]),
        ("CANCELLED", [False, False, False, True]),
    ],
)
def test_e06_transition_table(status, expected):
    actions = ["EDIT", "PAID", "SHIPPED", "CANCELLED"]
    assert [can_apply(status, action) for action in actions] == expected
