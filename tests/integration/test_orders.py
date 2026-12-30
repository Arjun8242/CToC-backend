from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, update

from app.main import app
from app.orders.models import Order, OrderItem

ORDERS = "/api/v1/orders"


def assert_no_orders(database):
    with database.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(Order)) == 0
        assert connection.scalar(select(func.count()).select_from(OrderItem)) == 0


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "fields"}
    assert body["error"]["code"] == code
    if status == 401:
        assert response.headers["WWW-Authenticate"] == "Bearer"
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
    assert all(set(field) == {"path", "type"} for field in fields)
    for sensitive_input in (
        "invalid-private-test-address",
        "unknown_private_key",
        "extra-secret-value",
    ):
        assert sensitive_input not in response.text
    assert_no_orders(database)


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer incorrect-key"},
        {"X-API-Key": "synthetic-integration-key"},
    ],
    ids=["missing", "incorrect", "legacy"],
)
def test_e03_every_order_route_requires_key(database, access_token, payload, headers):
    with TestClient(app, headers=headers) as client:
        assert_error(client.post(ORDERS, json=payload), 401, "UNAUTHORIZED")
        assert_error(client.get(ORDERS), 401, "UNAUTHORIZED")
        assert_error(client.get(f"{ORDERS}/{uuid4()}"), 401, "UNAUTHORIZED")
        assert_error(
            client.patch(f"{ORDERS}/{uuid4()}", json={"status": "PAID"}),
            401,
            "UNAUTHORIZED",
        )
        assert_error(client.post(f"{ORDERS}/{uuid4()}/cancel"), 401, "UNAUTHORIZED")
        assert client.get("/health").status_code == 200
        assert client.get("/docs").status_code == 200
        spec = client.get("/openapi.json").json()

    schemes = spec["components"]["securitySchemes"]
    for path, method in [
        (ORDERS, "post"),
        (ORDERS, "get"),
        (f"{ORDERS}/{{id}}", "get"),
        (f"{ORDERS}/{{id}}", "patch"),
        (f"{ORDERS}/{{id}}/cancel", "post"),
    ]:
        operation = spec["paths"][path][method]
        assert any(
            schemes[name]["scheme"] == "bearer"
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
    assert set(response.json()) == {"data"}
    order = response.json()["data"]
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
    assert read.json() == {"data": order}

    with database.connect() as connection:
        assert connection.scalar(select(Order.total_paise)) == 309_700
        assert connection.execute(
            select(OrderItem.position, OrderItem.product).order_by(OrderItem.position)
        ).all() == [(0, "Black tee"), (1, "Denim jeans")]


def test_e05_list_stable_pagination(client, database, payload):
    created = [client.post(ORDERS, json=payload) for _ in range(3)]
    assert [response.status_code for response in created] == [201, 201, 201]
    ids = sorted((response.json()["data"]["id"] for response in created), reverse=True)
    with database.begin() as connection:
        connection.execute(
            update(Order).values(created_at=datetime(2026, 1, 1, tzinfo=UTC))
        )

    first = client.get(ORDERS)
    assert first.status_code == 200
    assert first.json()["data"]["limit"] == 20
    assert first.json()["data"]["offset"] == 0
    assert [order["id"] for order in first.json()["data"]["orders"]] == ids
    assert all(
        order["items"] == payload["items"] for order in first.json()["data"]["orders"]
    )

    second = client.get(ORDERS, params={"limit": 1, "offset": 1})
    assert second.status_code == 200
    assert second.json()["data"] == {
        "orders": [first.json()["data"]["orders"][1]],
        "limit": 1,
        "offset": 1,
    }
    for offset in (3, 2**63):
        empty = client.get(ORDERS, params={"limit": 100, "offset": offset})
        assert empty.status_code == 200
        assert empty.json()["data"] == {"orders": [], "limit": 100, "offset": offset}


@pytest.mark.parametrize("query", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_e05_rejects_out_of_range_pagination(client, query):
    fields = assert_error(client.get(ORDERS, params=query), 422, "VALIDATION_ERROR")
    assert fields[0]["path"] == f"query.{next(iter(query))}"


def test_e05_missing_and_invalid_uuid(client):
    assert_error(client.get(f"{ORDERS}/{uuid4()}"), 404, "ORDER_NOT_FOUND")
    fields = assert_error(client.get(f"{ORDERS}/invalid-id"), 422, "VALIDATION_ERROR")
    assert fields == [{"path": "path.id", "type": "uuid_parsing"}]


def test_e09_failure_after_order_insert_rolls_back(client, database, payload):
    inserted_orders = []

    def fail_item_insert(mapper, connection, item):
        inserted_orders.append(connection.scalar(select(Order.id)))
        raise RuntimeError("private-test-failure")

    event.listen(OrderItem, "before_insert", fail_item_insert)
    try:
        response = client.post(ORDERS, json=payload)
    finally:
        event.remove(OrderItem, "before_insert", fail_item_insert)
    assert len(inserted_orders) == 1
    assert isinstance(inserted_orders[0], UUID)
    assert_error(response, 500, "INTERNAL_ERROR")
    assert "private-test-failure" not in response.text
    assert_no_orders(database)
    assert client.post(ORDERS, json=payload).status_code == 201


def test_order_survives_application_restart(database, access_token, payload):
    headers = {"Authorization": f"Bearer {access_token}"}
    with TestClient(app, headers=headers) as first:
        created = first.post(ORDERS, json=payload)
        assert created.status_code == 201
        previous_factory = app.state.session_factory
    with TestClient(app, headers=headers) as restarted:
        assert app.state.session_factory is not previous_factory
        response = restarted.get(created.headers["Location"])
        assert response.status_code == 200
        assert response.json() == created.json()


@pytest.fixture
def location(client, payload):
    return client.post(ORDERS, json=payload).headers["Location"]


def test_e06_invalid_patches(client, location, payload):
    original = client.get(location).json()
    for invalid in [
        {},
        {"status": None},
        {"items": None},
        {"customer": None},
        {"customer": {"name": "Demo"}},
        {"items": []},
        {"status": "CANCELLED"},
        {"status": "PAID", "items": payload["items"]},
        {"total_paise": 1},
    ]:
        assert_error(client.patch(location, json=invalid), 422, "VALIDATION_ERROR")
    assert_error(
        client.patch(location, json={"status": "SHIPPED"}), 409, "INVALID_TRANSITION"
    )
    assert client.get(location).json() == original
    missing = f"{ORDERS}/{uuid4()}"
    assert_error(client.patch(missing, json={"status": "PAID"}), 404, "ORDER_NOT_FOUND")
    assert_error(client.post(missing + "/cancel"), 404, "ORDER_NOT_FOUND")


@pytest.mark.parametrize("target", ["SHIPPED", "CANCELLED"])
def test_e06_paid_paths(client, location, payload, target):
    paid = client.patch(location, json={"status": "PAID"})
    assert paid.status_code == 200
    assert paid.json()["data"]["status"] == "PAID"
    assert_error(client.patch(location, json=payload), 409, "ORDER_LOCKED")
    if target == "SHIPPED":
        result = client.patch(location, json={"status": target})
        assert_error(client.post(location + "/cancel"), 409, "INVALID_TRANSITION")
    else:
        result = client.post(location + "/cancel")
    assert result.status_code == 200
    assert result.json()["data"]["status"] == target
    assert client.get(location).json() == result.json()


def test_e07_replace_lines_then_customer(client, location, payload):
    original = client.get(location).json()["data"]
    lines = [dict(payload["items"][0], quantity=1)]
    edited = client.patch(location, json={"items": lines}).json()["data"]
    assert edited["items"] == lines
    assert edited["total_paise"] == 79900
    assert edited["customer"] == original["customer"]
    assert edited["updated_at"] > original["updated_at"]
    customer = {"name": "Second Buyer", "email": "second@example.com"}
    result = client.patch(location, json={"customer": customer}).json()["data"]
    assert result["customer"] == customer
    assert result["items"] == lines
    assert result["total_paise"] == 79900
    assert result["created_at"] == original["created_at"]
    assert client.get(location).json()["data"] == result
    assert client.get(ORDERS).json()["data"]["orders"] == [result]
    assert client.patch(location, json=payload).json()["data"]["total_paise"] == 309700


def test_e08_repeat_cancel(client, location):
    first = client.post(location + "/cancel")
    second = client.post(location + "/cancel")
    assert first.status_code == second.status_code == 200
    assert first.json()["data"]["status"] == "CANCELLED"
    assert first.json() == second.json() == client.get(location).json()


def test_e08_ship_and_cancel_race(client, location):
    assert client.patch(location, json={"status": "PAID"}).status_code == 200
    start = Barrier(2, timeout=10)

    def change(target):
        start.wait()
        if target == "SHIPPED":
            return client.patch(location, json={"status": target})
        return client.post(location + "/cancel")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(change, ["SHIPPED", "CANCELLED"]))
    assert sorted(r.status_code for r in results) == [200, 409]
    for target, response in zip(["SHIPPED", "CANCELLED"], results, strict=True):
        if response.status_code == 200:
            assert response.json()["data"]["status"] == target
            assert client.get(location).json() == response.json()
        else:
            assert_error(response, 409, "INVALID_TRANSITION")


def test_e09_failed_replacement_restores_original(client, location, payload):
    original = client.get(location).json()
    remaining = []

    def fail_insert(mapper, connection, item):
        remaining.append(connection.scalar(select(func.count()).select_from(OrderItem)))
        raise RuntimeError("Injected replacement failure")

    event.listen(OrderItem, "before_insert", fail_insert)
    try:
        response = client.patch(location, json={"items": payload["items"][:1]})
    finally:
        event.remove(OrderItem, "before_insert", fail_insert)
    assert remaining == [0]
    assert_error(response, 500, "INTERNAL_ERROR")
    assert client.get(location).json() == original


def test_private_demo_sessions(client, payload):
    key = {"Idempotency-Key": "same-key"}
    first = client.post(ORDERS, json=payload, headers=key)
    path = first.headers["Location"]
    issued = client.post("/api/v1/auth/token").json()["data"]
    assert issued["expires_in"] == 1800
    other = {"Authorization": "Bearer " + issued["access_token"]}
    assert client.get(ORDERS, headers=other).json()["data"]["orders"] == []
    assert client.get(path, headers=other).status_code == 404
    assert client.patch(path, json={"status": "PAID"}, headers=other).status_code == 404
    assert client.post(path + "/cancel", headers=other).status_code == 404
    second = client.post(ORDERS, json=payload, headers=other | key)
    assert second.status_code == 201
    assert second.headers["Location"] != path
    assert client.get(path).json() == first.json()
