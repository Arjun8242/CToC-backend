# Code To Couture order API

The API lets one trusted store operator create, read, edit and cancel orders in PostgreSQL.
The implementation sequence is in [docs/PLAN.md](docs/PLAN.md).

## Quickstart

Install Python 3.12, [uv](https://docs.astral.sh/uv/), and Docker with Compose.
From the repository root, copy the settings template:

```sh
cp .env.example .env
```

In PowerShell, use `Copy-Item .env.example .env` instead. Set `API_KEY` in your
local `.env` before starting the app. Then run:

```sh
uv sync --locked --extra dev --python 3.12
docker compose up -d --wait postgres redis
uv run --locked --extra dev alembic upgrade head
uv run --locked --extra dev uvicorn app.main:app --reload
```

In another terminal, request `curl.exe -i http://127.0.0.1:8000/health` on Windows or
`curl -i http://127.0.0.1:8000/health` elsewhere. Expect HTTP 200 and
`{"data":{"status":"ok"}}`. Swagger is at [localhost:8000/docs](http://127.0.0.1:8000/docs)
and OpenAPI is at [localhost:8000/openapi.json](http://127.0.0.1:8000/openapi.json).

| Setting | Purpose |
|---|---|
| `DATABASE_URL` | Required PostgreSQL URL using the `postgresql+psycopg` driver. Environment variables override `.env`. |
| `API_KEY` | Required nonblank secret for all order routes. Health, Swagger, and OpenAPI are public. |
| `TEST_DATABASE_URL` | Dedicated disposable PostgreSQL URL for integration tests, set in the test shell. |
| `REDIS_URL` | Required Redis URL for the write counter. |
| `WRITE_LIMIT`, `WRITE_WINDOW_SECONDS` | Positive integers, defaulting to 20 writes per 60 seconds. |
| `TEST_REDIS_URL` | Dedicated Redis URL for integration tests. Each test uses a unique counter key. |
| `POSTGRES_PORT`, `REDIS_PORT` | Optional Compose host port overrides. Defaults are 5432 and 6379. Update the corresponding URLs if you change them. |

The example uses local-only credentials and loopback ports. Stop the services with
`docker compose down`. The PostgreSQL volume is retained.

## Create and read orders

In Swagger, select **Authorize**, enter the raw token from `API_KEY` (Swagger adds `Bearer`), and use **Try it out**
on an order route. For a shell request, set `API_KEY` in that shell to the same
value used by the running app.

```sh
curl -i http://127.0.0.1:8000/api/v1/orders \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  --data '{"customer":{"name":"Demo Buyer","email":"buyer@example.com"},"items":[{"product":"Black tee","quantity":2,"unit_price_paise":79900},{"product":"Denim jeans","quantity":1,"unit_price_paise":149900}]}'

curl -i -H "Authorization: Bearer ${API_KEY}" "http://127.0.0.1:8000/api/v1/orders?limit=20&offset=0"
```

Creation returns HTTP 201 and a `Location` path. Send an authenticated GET to
that path to retrieve the order. The example creates a `PENDING` order totaling
309700 paise in INR. The caller supplies the agreed unit prices and the server
calculates the total. List responses sort newest first, with descending UUIDs
breaking ties.

Successful responses wrap the health result, order, or page in `data`.
Errors use an `error` object with `code` and `fields`. Validation
fields report the `path` and Pydantic error `type` without echoing submitted values.

## Edit and cancel

Use the order's `Location` path for PATCH. A pending order accepts a complete
replacement customer, a complete replacement item list, or both. Omitted fields
stay unchanged. For example, this replacement reduces the sample total to 79900 paise.

```json
{"items":[{"product":"Black tee","quantity":1,"unit_price_paise":79900}]}
```

Send `{"status":"PAID"}` in a separate PATCH to mark a pending order paid.
Then send `{"status":"SHIPPED"}` to ship it. To cancel a pending or paid order,
POST to its `Location` with `/cancel` appended and an empty body. Cancellation
records the state without moving funds. Repeating it preserves the timestamp.
Shipped and cancelled orders are terminal. Illegal changes return 409.

PostgreSQL locks the order before checking its state. Concurrent valid edits
run in sequence and the last committed edit wins. Version checks for stale
edits are outside the current implementation.

## Retrying order creation

Add `-H "Idempotency-Key: demo-order-1"` to the create example. Retry with
the same key and payload to receive the original 201 response, the same
`Location` and `Idempotency-Replayed: true`. GET the location for current
state, since a replay still shows the original order after edits or cancellation.
Keys accept 1–128 letters or digits (ASCII) and the characters `._:-`.
Object field order is ignored. Changing a quantity or reordering lines returns
409. Each unkeyed create makes a new order.

PostgreSQL stores the validated request and original response alongside the
order in one transaction. A unique store/key pair resolves concurrent creates.
The losing transaction rolls back its order and lines before reading the winner.
The store identity survives credential rotation. Keys last for the demo lifetime,
so snapshots duplicate customer information and storage grows with usage.
A production system would need a retention policy.

## Write limits

Authenticated creates, retries, edits and cancellations share a sliding window
counter. Redis counts the current window plus the overlapping fraction of the
previous window. For example, 15 seconds into a 60-second window, 75% of the
previous count still applies. This estimates recent traffic using two counts
and assumes writes were evenly distributed within the previous window.

One atomic Redis script admits a write only if it fits the quota. A 429
includes the estimated wait for one slot in `Retry-After`, rounded up to seconds.
Rejected requests do not extend the wait. Reads and failed authentication
consume no quota. If Redis is unavailable, writes return 503 while reads continue.

## Persistence and verification

Alembic owns schema changes. The order table stores a UUID, a customer snapshot,
a constrained status, a positive BIGINT total in paise, and timezone-aware
timestamps. The composite index supports chronological pagination. Each line
belongs to an order and is keyed by its zero-based position. PostgreSQL enforces
the quantity and unit price bounds.

The application validates its database URL and API key at startup and creates
a lazy SQLAlchemy engine. The order service commits the order and its lines
in one transaction. Detail and list queries join the lines in the same SQL
statement so readers see a consistent snapshot during concurrent replacements.
Liveness reports whether the process can respond. Database and Redis readiness
are inspected through Compose.

```sh
uv run --locked --extra dev pytest -q tests/unit
uv run --locked --extra dev ruff check .
uv run --locked --extra dev ruff format --check .
```

Unit tests run without services. For integration tests, start a separate
Compose project on free ports and set both test URLs. Each test
migrates an isolated PostgreSQL schema and removes its own schema at teardown.
This PowerShell example uses port 55432 and a fresh Compose project:

```powershell
$env:POSTGRES_PORT = '55432'
$env:REDIS_PORT = '56379'
$env:TEST_REDIS_URL = 'redis://127.0.0.1:56379/1'
$env:TEST_DATABASE_URL = 'postgresql+psycopg://orders:orders_local@127.0.0.1:55432/orders'
docker compose -p ctoc-test up -d --wait postgres redis
uv run --locked --extra dev pytest -q
docker compose -p ctoc-test down --volumes
Remove-Item Env:POSTGRES_PORT, Env:TEST_DATABASE_URL, Env:REDIS_PORT, Env:TEST_REDIS_URL
```

To verify the migration round trip, use a freshly created disposable Compose
project and set `DATABASE_URL` to that project's database URL:

```sh
uv run --locked --extra dev alembic upgrade head
uv run --locked --extra dev alembic check
uv run --locked --extra dev alembic downgrade base
uv run --locked --extra dev alembic upgrade head
uv run --locked --extra dev alembic current
```

On POSIX shells, set shell environment variables with `export` and clear them
with `unset`. The downgrade drops the order tables. Use it only against the
disposable database.
