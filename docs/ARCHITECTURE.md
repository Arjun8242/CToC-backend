# Part 1 architecture and decisions

## Request flow

FastAPI routes validate credentials and apply the write quota. Pydantic validates inputs. A service owns the database transaction and calls pure functions for totals and status rules. SQLAlchemy persists the result in PostgreSQL. Build a response DTO inside the transaction and return it only after successful commit. Redis holds short-lived counters. PostgreSQL remains authoritative for orders and retries.

Suggested modules are app/main.py, config.py, db.py, auth.py, limiter.py and app/orders/{routes,schemas,models,service,rules}.py. Keep migrations, tests and proof in separate directories. Introduce abstractions only when they simplify actual code.

## Storage

| Table | Columns and constraints |
|---|---|
| orders | UUID primary key, nullable demo_id for legacy rows, customer_name, customer_email, status with CHECK, total_paise BIGINT positive, created_at and updated_at TIMESTAMPTZ. Index (created_at, id) for listing. |
| order_items | order_id FK, position, product, quantity, unit_price_paise. Primary key (order_id, position). Enforce numeric bounds with CHECK. |
| create_requests | store_id, key, normalized request JSONB, order_id FK, response JSONB. Unique (store_id, key). Use the signed session UUID as store_id. |

Keep customer and price snapshots. Currency is fixed. Aggregate totals can exceed a 32-bit integer. Calculate sum(quantity × unit_price_paise) once per mutation and write it with the lines. Fetch page items in a batch. Use Alembic for all schema changes.

## Transaction algorithms

**Create without a key.** Validate, compute total, insert the order and all ordered lines in one transaction. Assign the UUID and UTC timestamps in the application so the response can be validated before commit. SQLAlchemy writes the order and its lines automatically at commit. Roll back on any failure.

**Create with a key.** Use PostgreSQL READ COMMITTED. Compare validated JSON values, ignoring object key order while preserving array order. For this small demo, use a unique insert at the end of the same transaction.

1. Look up an existing committed request by session and key. If found, compare the normalized payload. Replay or return 409.
2. On a miss, create the order and lines, flush, and construct the original response. Insert the complete create_requests row in the same transaction. Commit once.
3. If a concurrent request wins the named store/key unique constraint, roll back the entire losing transaction including its tentative order. In a fresh transaction read the winning row and compare or replay. Do not translate unrelated constraint failures into replays.
4. Retain keys for the demo lifetime. Explain the extra storage and duplicated personal data. A production version needs a retention policy. Never make external calls inside this transaction.

**Edit, transition or cancel.** Lock the order row with SELECT FOR UPDATE before reading its state. Read lines separately within that transaction. Revalidate the transition after obtaining the lock. For replacement, execute DELETE immediately and expire the loaded collection before reusing positions. Preserve created_at. Advance updated_at for changes. Repeated cancellation returns the current cancelled representation without changing time. Two valid concurrent edits serialize with last committed edit winning. Version-based stale edit detection is outside scope.

## Write quota

Default 20 authenticated writes per 60 seconds per store, shared across all write routes. Replays count. Reads, failed authentication and quota rejections are exempt. An atomic Lua script uses Redis time to rotate two counters and admits a request when current + previous × remaining fraction + 1 fits the limit. This sliding window counter approximates the distribution of previous writes. Expire state once both windows have aged out. Round the estimated delay for one available slot up to a positive number of seconds for Retry-After. Use short timeouts and return 503 for writes during Redis outages while keeping reads available. Keep raw keys out of Redis identifiers.

## Configuration

Use DATABASE_URL, TEST_DATABASE_URL, REDIS_URL, TEST_REDIS_URL, JWT_SECRET, WRITE_LIMIT and WRITE_WINDOW_SECONDS. Validate required settings and avoid printing connection strings. Verify HS256 JWT signatures and require sub, iat and exp. The server generates a random UUID subject per 30-minute session. Scope every order query and lock by that UUID. Keep one global store quota across sessions. Keep .env ignored. Use a dedicated disposable database and isolated Redis namespace for tests. Do not run destructive setup against application resources.
