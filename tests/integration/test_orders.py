from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, update

from app.main import app
from app.orders.models import Order, OrderItem

ORDERS = "/api/v1/orders"


@pytest.fixture
def payload():
    return {
        "customer": {"name": "Demo Buyer", "email": "buyer@example.com"},
        "items": [
            {"product": "Black tee", "quantity": 2, "unit_price_paise": 79_900},
            {"product": "Denim jeans", "quantity": 1, "unit_price_paise": 149_900},
        ],
    }


def assert_no_orders(database):
    with database.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(Order)) == 0
        assert connection.scalar(select(func.count()).select_from(OrderItem)) == 0


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "fields"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]
    return body["error"]["fields"]


@pytest.mark.parametrize(
    ("path", "value", "error_path"),
    [
        (("items", 0, "product"), "   ", "body.items.0.product"),
        (("items", 0, "product"), "Tee\x00shirt", "body.items.0.product"),
        (("customer", "email"), "invalid-private-test-address", "body.customer.email"),
        (("items",), [], "body.items"),
        (
            ("items",),
            [{"product": "Tee", "quantity": 1, "unit_price_paise": 1}] * 101,
            "body.items",
        ),
        (("items", 0, "quantity"), 0, "body.items.0.quantity"),
        (("items", 0, "unit_price_paise"), -1, "body.items.0.unit_price_paise"),
        (("items", 0, "quantity"), 1.0, "body.items.0.quantity"),
        (("items", 0, "quantity"), True, "body.items.0.quantity"),
        (("items", 0, "quantity"), "2", "body.items.0.quantity"),
        (("items", 0, "quantity"), None, "body.items.0.quantity"),
        (("customer", "unknown_private_key"), "extra-secret-value", "body.customer"),
        (("total_paise",), 309_700, "body"),
    ],
)
def test_e02_invalid_create_does_not_write(
    client, database, payload, path, value, error_path
):
    target = payload
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    response = client.post(ORDERS, json=payload)
    fields = assert_error(response, 422, "VALIDATION_ERROR")
    assert any(field["path"] == error_path for field in fields)
    assert all(set(field) == {"path", "message"} for field in fields)
    for sensitive_input in (
        "invalid-private-test-address",
        "unknown_private_key",
        "extra-secret-value",
    ):
        assert sensitive_input not in response.text
    assert_no_orders(database)


@pytest.mark.parametrize(
    "headers", [{}, {"X-API-Key": "incorrect-key"}], ids=["missing", "incorrect"]
)
def test_e03_every_order_route_requires_key(database, api_key, payload, headers):
    with TestClient(app, headers=headers) as client:
        assert_error(client.post(ORDERS, json=payload), 401, "UNAUTHORIZED")
        assert_error(client.get(ORDERS), 401, "UNAUTHORIZED")
        assert_error(client.get(f"{ORDERS}/{uuid4()}"), 401, "UNAUTHORIZED")
        assert client.get("/health").status_code == 200
        assert client.get("/docs").status_code == 200
        spec = client.get("/openapi.json").json()

    schemes = spec["components"]["securitySchemes"]
    for path, method in [
        (ORDERS, "post"),
        (ORDERS, "get"),
        (f"{ORDERS}/{{id}}", "get"),
    ]:
        operation = spec["paths"][path][method]
        assert any(
            schemes[name]["name"] == "X-API-Key"
            for entry in operation["security"]
            for name in entry
        )
        assert "401" in operation["responses"]
        assert "422" in operation["responses"]
    assert "security" not in spec["paths"]["/health"]["get"]
    assert_no_orders(database)


def test_e04_create_and_read(client, database, payload):
    payload["customer"]["name"] = "  Demo Buyer  "
    payload["items"][0]["product"] = "  Black tee  "
    response = client.post(ORDERS, json=payload)
    assert response.status_code == 201, response.text
    order = response.json()
    location = response.headers["Location"]
    assert location == f"{ORDERS}/{UUID(order['id'])}"
    assert order["customer"] == {"name": "Demo Buyer", "email": "buyer@example.com"}
    assert [item["product"] for item in order["items"]] == ["Black tee", "Denim jeans"]
    assert order["items"][1] == payload["items"][1]
    assert order["total_paise"] == 309_700
    assert order["currency"] == "INR"
    assert order["status"] == "PENDING"
    assert order["created_at"] == order["updated_at"]
    assert order["created_at"].endswith("Z")
    assert datetime.fromisoformat(order["created_at"]).tzinfo == UTC
    read = client.get(location)
    assert read.status_code == 200
    assert read.json() == order

    with database.connect() as connection:
        assert connection.scalar(select(Order.total_paise)) == 309_700
        assert connection.execute(
            select(OrderItem.position, OrderItem.product).order_by(OrderItem.position)
        ).all() == [(0, "Black tee"), (1, "Denim jeans")]


def test_e05_list_stable_pagination(client, database, payload):
    created = [client.post(ORDERS, json=payload) for _ in range(3)]
    assert [response.status_code for response in created] == [201, 201, 201]
    ids = sorted((response.json()["id"] for response in created), reverse=True)
    with database.begin() as connection:
        connection.execute(
            update(Order).values(created_at=datetime(2026, 1, 1, tzinfo=UTC))
        )

    first = client.get(ORDERS)
    assert first.status_code == 200
    assert first.json()["limit"] == 20
    assert first.json()["offset"] == 0
    assert [order["id"] for order in first.json()["orders"]] == ids
    assert all(order["items"] == payload["items"] for order in first.json()["orders"])

    second = client.get(ORDERS, params={"limit": 1, "offset": 1})
    assert second.status_code == 200
    assert second.json() == {
        "orders": [first.json()["orders"][1]],
        "limit": 1,
        "offset": 1,
    }
    for offset in (3, 2**63):
        empty = client.get(ORDERS, params={"limit": 100, "offset": offset})
        assert empty.status_code == 200
        assert empty.json() == {"orders": [], "limit": 100, "offset": offset}


@pytest.mark.parametrize("query", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_e05_rejects_out_of_range_pagination(client, query):
    fields = assert_error(client.get(ORDERS, params=query), 422, "VALIDATION_ERROR")
    assert fields[0]["path"] == f"query.{next(iter(query))}"


def test_e05_missing_and_invalid_uuid(client):
    assert_error(client.get(f"{ORDERS}/{uuid4()}"), 404, "ORDER_NOT_FOUND")
    fields = assert_error(client.get(f"{ORDERS}/invalid-id"), 422, "VALIDATION_ERROR")
    assert fields[0]["path"] == "path.id"


def test_e09_failure_after_order_flush_rolls_back(client, database, payload):
    factory = client.app.state.session_factory

    def fail_item_flush(session, flush_context, instances):
        if any(isinstance(row, OrderItem) for row in session.new):
            assert (
                session.connection().scalar(select(func.count()).select_from(Order))
                == 1
            )
            raise RuntimeError("private-test-failure")

    event.listen(factory, "before_flush", fail_item_flush)
    try:
        response = client.post(ORDERS, json=payload)
    finally:
        event.remove(factory, "before_flush", fail_item_flush)
    assert_error(response, 500, "INTERNAL_ERROR")
    assert "private-test-failure" not in response.text
    assert_no_orders(database)
    assert client.post(ORDERS, json=payload).status_code == 201


def test_order_survives_application_restart(database, api_key, payload):
    headers = {"X-API-Key": api_key}
    with TestClient(app, headers=headers) as first:
        created = first.post(ORDERS, json=payload)
        assert created.status_code == 201
        previous_factory = first.app.state.session_factory
    with TestClient(app, headers=headers) as restarted:
        assert restarted.app.state.session_factory is not previous_factory
        response = restarted.get(created.headers["Location"])
        assert response.status_code == 200
        assert response.json() == created.json()
