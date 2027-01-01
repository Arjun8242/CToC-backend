# Build milestones

The timeline is a suggestion. Keep the final day available for recording and submission. Record the actual commands and results below each milestone as work proceeds.

- [x] **M1 · Local foundation**

  Set up pyproject.toml, locked dependencies, environment example, git exclusions, Docker Compose for PostgreSQL and Redis, FastAPI, GET /health, SQLAlchemy sessions and Alembic. Migrate orders and order_items. Add a liveness test and quickstart README. Verify a clean database upgrade, startup and health request. Check a downgrade and re-upgrade on a disposable database.

  Verified on Windows with Python 3.12.16:

  - `uv sync --locked --extra dev --python 3.12` installed the locked environment. `uv run --locked --extra dev pytest -q` reported 2 passed.
  - `ruff check .`, `ruff format --check .` and `docker compose config --quiet` passed. The first format check flagged three files and passed after formatting.
  - `docker compose -p ctoc-m1-codex-verify up -d --wait postgres redis` started both services on isolated loopback ports. Redis returned `PONG`.
  - Alembic `upgrade head`, `downgrade base` and `upgrade head` passed on disposable PostgreSQL. The database started empty, downgrade removed both order tables, and re-upgrade reached revision `0001`. Alembic `check` found no pending changes after each upgrade. A smoke check exercised BIGINT totals, the listing index, foreign and primary keys, check constraints, and rollback.
  - `python -m uvicorn app.main:app` started successfully on a free loopback port. Live requests to `/health`, `/docs` and `/openapi.json` returned HTTP 200. Liveness returned `{"status":"ok"}`.
  - The first pytest run reported a Starlette test-client deprecation. Switching to the supported test dependency and refreshing the lock resolved it. The E01–E17 scenarios are scheduled under later milestones.

- [x] **M2 · Create and read**

  Implement API key authentication, error mapping, validation, totals, create, detail and list. Document Swagger authorization and example requests. Run E01–E05 and applicable E09 tests. Verify data survives an app restart.

  Verified on Windows with Python 3.12.16 and a disposable PostgreSQL 16 Compose project:

  - `uv sync --locked --extra dev --python 3.12` and `uv lock --check` passed. `uv run --locked --extra dev pytest -q` ran with `TEST_DATABASE_URL` set and reported 28 passed.
  - E01–E02 passed for integer totals, request validation, safe error paths, and zero rows after rejected creates. E03 passed for missing and incorrect keys on all three order operations. Swagger, OpenAPI, and liveness stayed public.
  - E04 passed for create, `Location` lookup, persisted lines and totals, and UTC timestamps. E05 passed for timestamp ties, bounded pagination, and UUID errors.
  - E09 create passed. An injected failure after the order flush returned a sanitized 500, left both tables empty, and allowed a subsequent create. E09 edit remains scheduled for M3.
  - `alembic upgrade head` and `alembic check` passed with the existing M1 schema. A live POST returned 201. After stopping and restarting Uvicorn, detail and list returned the same order. A separate Uvicorn run with an unavailable database returned 503 for list and 200 for liveness.
  - `ruff check .` and `ruff format --check .` passed. The first format check flagged a route signature and passed after formatting.

- [x] **M3 · Edit and cancel**

  Implement the transition table, locked mutations, line replacement and repeat cancellation. Run E06–E09 and all prior checks. At this point the core assignment should work independently of bonus features.

  Verified with Python 3.12 and isolated PostgreSQL and Redis services:

  - `python -m pytest -q -x` with `TEST_DATABASE_URL` set reported 40 passed and zero skipped. E01–E05 passed including bearer authentication on all five order operations.
  - E06 covered all 16 state-table cells, both paid paths and invalid PATCH bodies. E07 verified ordered line replacement, recalculated totals, customer-only edits and preserved creation time.
  - E08 verified unchanged repeat cancellation and a synchronized shipping/cancellation race with one 200, one 409 and a matching stored winner. E09 injected failures after the parent insert and after line deletion. Both transactions rolled back.
  - `docker compose -p ctoc-m3-isolated up -d --wait postgres redis` passed and Redis returned PONG. Alembic upgrade, downgrade and re-upgrade passed with no schema drift. Seven constraint checks, the listing index and the maximum basket passed.
  - Live Uvicorn requests verified health, Swagger, OpenAPI, create, payment and cancellation. A second process read the same cancelled order through detail and list. Database outage returned 503 while health stayed available.
  - `uv lock --check --offline`, locked sync, `ruff check .`, `ruff format --check .` and `pyright --pythonversion 3.12 app tests migrations` passed.

- [x] **M4 · Bonus reliability**

  Migrate create_requests. Implement transactional replay and Redis write limits. Run E10–E14 plus regression tests. Document trade-offs including stale replay snapshots, key lifetime and Redis failures.

  Verified with Python 3.12 and disposable PostgreSQL 16 and Redis 7 services:

  - `docker compose -p ctoc-m4-check up -d --wait postgres redis` started healthy services. With both test URLs set, `python -m pytest -q -x` reported 48 passed, zero skipped, covering E01–E14.
  - E10–E11 verified original 201 snapshots and Location after cancellation, reordered JSON keys, changed quantities returning 409 and distinct unkeyed creates.
  - E12 synchronized callers after lookup misses. Eight identical creates produced one original and seven replays. Conflicting payloads produced one 201 and one 409. Each race committed one request, one order and two lines.
  - E13 verified rollback before commit, successful retry and key validation. E14 exercised mixed writes with a two-request window, positive Retry-After, expiry, replay accounting and authentication failures.
  - A live Uvicorn check stopped the isolated Redis service. All three writes returned 503, detail and list remained available, and writes recovered after restart. Restarting Uvicorn preserved the original keyed response and current cancelled state. Database outage, health, docs and OpenAPI checks passed.
  - Alembic upgrade to 0002, downgrade to base and re-upgrade passed. Both schema checks found no drift. Nine database constraints, the listing index and the maximum total passed.
  - Locked sync, `uv lock --check --offline`, `ruff check .`, `ruff format --check .` and `pyright --pythonversion 3.12 app tests migrations` passed. Public deployment evidence remains scheduled for M6.

- [x] **M5 · Reproducibility and deployment preparation**

  Add a production Dockerfile, startup command using the host port, migration procedure, bounded live verification script, OpenAPI examples and final local README. Run E15. Confirm setup from a clean clone and check for accidentally tracked secrets. Prepare deployment instructions for Render or an equivalent host.

  Verified E01–E15 locally from the M5 implementation and a fresh clone of `b5db34b`:

  - `uv sync --locked --extra dev --python 3.12` created a fresh environment. With isolated PostgreSQL and Redis test URLs, `uv run --locked --extra dev pytest -q` reported 50 passed, zero skipped. This included sliding-window contention and OpenAPI checks across all six operations.
  - `uv lock --check`, `ruff check .`, `ruff format --check .` and Pyright passed. A tracked-file scan found no credential files or matching secret patterns. Local Compose placeholders are intentional.
  - `docker build -t ctoc-m5-check .` succeeded. Running `python -m alembic upgrade head` and `python -m alembic current` inside the image confirmed revision 0002. The isolated upgrade/downgrade/re-upgrade, schema drift checks, nine constraints, maximum total, restart and dependency outages also passed.
  - The image ran as UID 10001 with PORT=8179. HTTP checks confirmed health, Swagger UI HTML and the generated OpenAPI example. `python scripts/verify_live.py http://127.0.0.1:18179` verified create, replay, list, edit, cancellation and read-back. With a fresh two-write quota over four seconds, `--quota 2` observed 201, 201, 429 with Retry-After 6, then a successful 201 replay.
  - The README documents Docker-host release steps. All requests used loopback. Public verification and captured evidence remain in M6.

- [x] **M6 · Live proof**

  With authorized hosting access, deploy, apply migrations once and run E16–E17. Capture sanitized live examples and rate-limit evidence. Update real URLs in the README. Mark missing evidence as pending if access is unavailable. Hand off the walkthrough outline to Arjun. Keep Part 2 and the recording tracked separately.

  Verified on 2026-12-29 UTC:

  - `render blueprints validate render.yaml` passed. Render deployed revision `6d99e06` with a private Key Value instance. Applied the SQL from `python -m alembic upgrade head --sql` once in a transaction on the empty Neon database and verified revision 0002.
  - E01–E15 passed. The clean clone used `uv sync --locked --extra dev --python 3.12` and `uv run --locked --extra dev pytest -q` with both test URLs. All 50 tests passed without skips. The first invocation used the workspace interpreter path, corrected to the clone's uv environment. Ruff, Pyright, lock and credential checks passed.
  - The isolated migration round trip, nine constraint checks, restart, database and Redis outages, production image startup and HTTP checks passed. The initial local quota recovery check failed. Added HTTP status diagnostics and a half-second margin after Retry-After. Both local modes passed on rerun.
  - E16 exercised every operation over public HTTPS. [Captured examples](../proof/live-examples.md) include replay, updated totals, retained cancellation and 401/409 responses. Swagger uses the captured success examples.
  - E17 ran `python scripts/verify_live.py https://ctoc-orders-zydj.onrender.com --quota 20`. Attempt 21 returned 429. The single recovery retry matched the original 201 response and Location. [Quota log](../proof/rate-limit.txt).
  - The [walkthrough outline](DELIVERY.md#recording-outline-for-arjun) is ready. The recording, Part 2 design, private reviewer access and submission remain separate.

## Reviewer JWT access (2026-12-30)

- Deployed `c5b07af` with a dedicated JWT signing secret and migration 0003. Legacy orders remain unassigned. Public demo sessions replace the private reviewer key handoff.
- `python -m pytest -q -x` passed all 52 tests with isolated PostgreSQL and Redis. Alembic upgrade, check and downgrade to 0002 passed locally. The generated upgrade SQL applied on Neon and returned 0003. Ruff lint and formatting, Pyright, lock check and Render Blueprint validation passed.
- Live Swagger, missing JWT (401), issuance, 30-minute lifetime and [two-session isolation](../proof/live-examples.md) passed. `python scripts/verify_live.py https://ctoc-orders-zydj.onrender.com` passed create, replay, list, edit, cancel and read-back. The shared quota was tested locally. Live E17 evidence is from M6.

## JWT load-test evidence

On 2027-01-01 UTC, `python scripts/verify_live.py https://ctoc-orders-zydj.onrender.com --quota 20` passed E17. The [input and output](../proof/load-test.txt) show 20 accepted writes, HTTP 429 on attempt 21 and a successful replay after Retry-After of 60 seconds. All 11 unit tests, Ruff checks and Pyright for the script passed.

## Suggested command interface

Make these commands work or document exact equivalents. These are implementation targets.

```sh
python -m pip install -e ".[dev]"
docker compose up -d --wait postgres redis
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
python -m pytest -q tests/unit
python -m pytest -q tests/integration
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

Document how to load configuration, prepare isolated test services, and run verification from another terminal. Ensure dev dependencies include the chosen test and lint tools.
