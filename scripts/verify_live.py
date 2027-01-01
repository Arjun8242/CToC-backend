"""Exercise one authorized API origin with synthetic data and bounded requests."""

import argparse
import json
from datetime import UTC, datetime
from time import perf_counter, sleep
from urllib.parse import urlsplit
from uuid import uuid4

import httpx2

ORDERS = "/api/v1/orders"
BODY = {
    "customer": {"name": "Demo Buyer", "email": "buyer@example.com"},
    "items": [
        {"product": "Black tee", "quantity": 2, "unit_price_paise": 79900},
        {"product": "Denim jeans", "quantity": 1, "unit_price_paise": 149900},
    ],
}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def verify(client: httpx2.Client, limit: int | None) -> None:
    key = {"Idempotency-Key": uuid4().hex}

    def create() -> httpx2.Response:
        return client.post(ORDERS, headers=key, json=BODY)

    if limit is not None:
        print("Input: POST", ORDERS, "with a fresh JWT and one reused idempotency key")
        print(json.dumps(BODY))
        print(
            f"Sequential writes: up to {limit + 1}, stop at first 429, retry once after Retry-After"
        )
        print("Output:")
    start = perf_counter()
    first = create()
    check(first.status_code == 201, f"Create failed ({first.status_code})")
    order = first.json()["data"]
    path = f"{ORDERS}/{order['id']}"
    check(
        first.headers.get("Location") == path and order["total_paise"] == 309700,
        "Invalid create response",
    )

    def check_replay(response: httpx2.Response) -> None:
        check(
            response.status_code == 201, f"Replay returned HTTP {response.status_code}"
        )
        check(
            response.headers.get("Idempotency-Replayed") == "true"
            and response.headers.get("Location") == path
            and response.json() == first.json(),
            "Replay did not match the original order",
        )

    if limit is not None:
        print(
            f"attempt=1 status=201 replay=false latency_ms={first.elapsed.total_seconds() * 1000:.1f}"
        )
        for attempt in range(2, limit + 2):
            result = create()
            delay = int(result.headers.get("Retry-After", "0"))
            replay = result.headers.get("Idempotency-Replayed") == "true"
            print(
                f"attempt={attempt} status={result.status_code} replay={replay} retry_after={delay} latency_ms={result.elapsed.total_seconds() * 1000:.1f}"
            )
            if result.status_code == 429:
                check(
                    attempt == limit + 1 and 1 <= delay <= 300,
                    "Unexpected quota or retry interval",
                )
                elapsed = perf_counter() - start
                print(
                    f"Burst: {limit} accepted, 1 throttled in {elapsed:.2f}s ({attempt / elapsed:.2f} requests/s)"
                )
                print("429 body:", result.json()["error"]["code"])
                # Cross the server's time boundary even with small client clock drift.
                sleep(delay + 0.5)
                check_replay(create())
                print(
                    f"attempt={attempt + 1} status=201 replay=true recovered=true matched_original_id_body_location=true"
                )
                return
            check_replay(result)
        raise SystemExit("No 429 within the request budget")

    check_replay(create())
    page = client.get(ORDERS)
    check(
        page.status_code == 200 and order in page.json()["data"]["orders"],
        "List failed",
    )
    item = dict(BODY["items"][0], quantity=1)
    edit = client.patch(path, json={"items": [item]})
    check(
        edit.status_code == 200 and edit.json()["data"]["total_paise"] == 79900,
        "Edit failed",
    )
    cancel = client.post(path + "/cancel")
    check(
        cancel.status_code == 200 and cancel.json()["data"]["status"] == "CANCELLED",
        "Cancel failed",
    )
    detail = client.get(path)
    check(
        detail.status_code == 200 and detail.json() == cancel.json(), "Read-back failed"
    )
    print("Create, replay, list, edit, cancel and read-back passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument(
        "--quota", type=int, help="Expected limit in a fresh window (1–100)"
    )
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    local = origin.hostname in {"localhost", "127.0.0.1", "::1"}
    check(
        bool(origin.hostname)
        and (origin.scheme == "https" or (local and origin.scheme == "http"))
        and origin.username is None
        and origin.path in ("", "/")
        and not origin.query
        and not origin.fragment,
        "Use an HTTPS origin or HTTP on loopback",
    )
    check(args.quota is None or 1 <= args.quota <= 100, "Quota must be 1–100")
    print(datetime.now(UTC).isoformat(), origin.hostname)
    with httpx2.Client(
        base_url=args.origin, timeout=90, follow_redirects=False
    ) as client:
        health = client.get("/health")
        check(
            health.status_code == 200 and health.json() == {"data": {"status": "ok"}},
            "Health failed",
        )
        issued = client.post("/api/v1/auth/token")
        check(issued.status_code == 200, "Token issuance failed")
        token = issued.json()["data"]["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        verify(client, args.quota)


if __name__ == "__main__":
    main()
