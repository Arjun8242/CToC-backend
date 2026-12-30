from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier
from time import sleep

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select

from app import limiter
from app.main import app
from app.orders import service
from app.orders.models import CreateRequest, Order, OrderItem

ORDERS = "/api/v1/orders"
KEY = {"Idempotency-Key": "demo:order-1"}


def counts(database):
    with database.connect() as connection:
        return tuple(
            connection.scalar(select(func.count()).select_from(model))
            for model in (Order, OrderItem, CreateRequest)
        )


def test_e10_snapshot_after_cancel(client, payload, database):
    created = client.post(ORDERS, json=payload, headers=KEY)
    assert created.status_code == 201
    location = created.headers["Location"]
    assert client.post(location + "/cancel").status_code == 200
    reordered = dict(reversed(payload.items()))
    reordered["customer"] = dict(reversed(payload["customer"].items()))
    retry = client.post(ORDERS, json=reordered, headers=KEY)
    assert retry.status_code == 201
    assert retry.headers["Idempotency-Replayed"] == "true"
    assert retry.headers["Location"] == location
    assert retry.json() == created.json()
    assert client.get(location).json()["data"]["status"] == "CANCELLED"
    assert counts(database) == (1, 2, 1)


def test_e11_changed_payload_and_unkeyed_creates(client, payload, database):
    assert client.post(ORDERS, json=payload, headers=KEY).status_code == 201
    payload["items"][0]["quantity"] += 1
    conflict = client.post(ORDERS, json=payload, headers=KEY)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    first = client.post(ORDERS, json=payload)
    second = client.post(ORDERS, json=payload)
    assert first.status_code == second.status_code == 201
    assert first.headers["Location"] != second.headers["Location"]
    assert counts(database) == (3, 6, 1)


@pytest.mark.parametrize("different", [False, True])
def test_e12_concurrent_misses(client, payload, database, monkeypatch, different):
    requests = [deepcopy(payload) for _ in range(2 if different else 8)]
    if different:
        requests[1]["items"][0]["quantity"] += 1
    start = Barrier(len(requests), timeout=15)
    add_order = service.add_order

    def after_miss(session, demo_id, body):
        start.wait()
        return add_order(session, demo_id, body)

    monkeypatch.setattr(service, "add_order", after_miss)
    with ThreadPoolExecutor(max_workers=len(requests)) as pool:
        futures = [
            pool.submit(client.post, ORDERS, json=body, headers=KEY)
            for body in requests
        ]
        results = [future.result() for future in futures]
    assert counts(database) == (1, 2, 1)
    if different:
        assert sorted(r.status_code for r in results) == [201, 409]
        loser = next(r for r in results if r.status_code == 409)
        assert loser.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    else:
        assert all(r.status_code == 201 for r in results)
        assert len({r.json()["data"]["id"] for r in results}) == 1
        assert (
            sum(r.headers.get("Idempotency-Replayed") == "true" for r in results) == 7
        )
    winner = next(
        r
        for r in results
        if "Idempotency-Replayed" not in r.headers and r.status_code == 201
    )
    assert client.get(winner.headers["Location"]).json() == winner.json()


def test_e13_abort_and_retry(client, payload, database):
    factory = app.state.session_factory
    records = []

    def abort(session):
        records.append(session.scalar(select(func.count()).select_from(CreateRequest)))
        raise RuntimeError("abort before commit")

    event.listen(factory, "before_commit", abort)
    try:
        failed = client.post(ORDERS, json=payload, headers=KEY)
    finally:
        event.remove(factory, "before_commit", abort)
    assert failed.status_code == 500
    assert records == [1]
    assert counts(database) == (0, 0, 0)
    retry = client.post(ORDERS, json=payload, headers=KEY)
    assert retry.status_code == 201
    assert "Idempotency-Replayed" not in retry.headers
    assert counts(database) == (1, 2, 1)


def test_e13_key_format(client, payload, database):
    for key in ("", "invalid key", "a/b", "x" * 129):
        result = client.post(ORDERS, json=payload, headers={"Idempotency-Key": key})
        assert result.status_code == 422
    assert counts(database) == (0, 0, 0)
    assert (
        client.post(
            ORDERS, json=payload, headers={"Idempotency-Key": "x" * 128}
        ).status_code
        == 201
    )


def test_e14_shared_quota(database, access_token, payload, monkeypatch):
    monkeypatch.setenv("WRITE_LIMIT", "2")
    monkeypatch.setenv("WRITE_WINDOW_SECONDS", "2")
    with TestClient(app, headers={"Authorization": f"Bearer {access_token}"}) as client:
        invalid = client.post(
            ORDERS, json=payload, headers={"Authorization": "Bearer wrong"}
        )
        assert invalid.status_code == 401
        created = client.post(ORDERS, json=payload, headers=KEY)
        assert created.status_code == 201
        location = created.headers["Location"]
        assert client.get(location).status_code == 200
        assert client.patch(location, json={"status": "PAID"}).status_code == 200
        limited = client.post(location + "/cancel")
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
        delay = int(limited.headers["Retry-After"])
        assert 1 <= delay <= 3
        assert client.get(location).json()["data"]["status"] == "PAID"
        sleep(delay + 0.1)
        assert client.post(location + "/cancel").status_code == 200
        # The old window still contributes one write after the first slot opens.
        replay = client.post(ORDERS, json=payload, headers=KEY)
        if replay.status_code == 429:
            sleep(int(replay.headers["Retry-After"]) + 0.1)
            replay = client.post(ORDERS, json=payload, headers=KEY)
        assert replay.status_code == 201
        assert client.post(ORDERS, json=payload).status_code == 429
        assert counts(database) == (1, 2, 1)


def test_e14_previous_window_limits_concurrent_writes(client, payload, monkeypatch):
    monkeypatch.setattr(app.state.settings, "write_limit", 4)
    redis = app.state.redis
    key = f"orders:writes:sliding:{limiter.STORE_ID}:60"
    seconds, micros = redis.time()
    now = seconds * 1000 + micros // 1000
    # Four writes in the last bucket, 32 seconds into the new one.
    # The weighted usage is 4 * 28/60, leaving room for two writes.
    redis.hset(key, mapping={"start": now - 92000, "current": 4})
    redis.expire(key, 120)
    start = Barrier(6, timeout=10)

    def attempt():
        start.wait()
        return client.post(ORDERS, json=payload).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [pool.submit(attempt) for _ in range(6)]
    assert sorted(f.result() for f in results) == [201, 201, 429, 429, 429, 429]
    assert redis.hmget(key, "current", "previous") == [b"2", b"4"]
    assert 0 < redis.ttl(key) <= 88


def test_e14_unavailable_redis(database, access_token, payload, monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:1/0")
    with TestClient(app, headers={"Authorization": f"Bearer {access_token}"}) as client:
        failed = client.post(ORDERS, json=payload)
        assert failed.status_code == 503
        assert failed.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
        assert client.get(ORDERS).status_code == 200
        assert counts(database) == (0, 0, 0)
