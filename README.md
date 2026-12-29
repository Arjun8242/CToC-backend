# Code To Couture order API

Milestone 1 provides the local FastAPI application, PostgreSQL schema, and public
process liveness endpoint. The implementation sequence is in [docs/PLAN.md](docs/PLAN.md).

## Quickstart

Install Python 3.12, [uv](https://docs.astral.sh/uv/), and Docker with Compose.
From the repository root, run:

```sh
cp .env.example .env
uv sync --locked --extra dev --python 3.12
docker compose up -d --wait postgres redis
uv run --locked --extra dev alembic upgrade head
uv run --locked --extra dev uvicorn app.main:app --reload
```

In PowerShell, use `Copy-Item .env.example .env` for the first command. In another
terminal, request `curl.exe -i http://127.0.0.1:8000/health` on Windows or
`curl -i http://127.0.0.1:8000/health` elsewhere. Expect HTTP 200 and
`{"status":"ok"}`. Swagger is at [localhost:8000/docs](http://127.0.0.1:8000/docs)
and OpenAPI is at [localhost:8000/openapi.json](http://127.0.0.1:8000/openapi.json).

| Setting | Purpose |
|---|---|
| `DATABASE_URL` | Required PostgreSQL URL using the `postgresql+psycopg` driver. Environment variables override `.env`. |
| `REDIS_URL` | Local Redis address reserved for the write limiter milestone. |
| `POSTGRES_PORT`, `REDIS_PORT` | Optional Compose host port overrides. Defaults are 5432 and 6379. Update the corresponding URLs if you change them. |

The example uses local-only credentials and loopback ports. Stop the services with
`docker compose down`. The PostgreSQL volume is retained.

## Persistence and verification

Alembic owns schema changes. The order table stores a UUID, a customer snapshot,
a constrained status, a positive BIGINT total in paise, and timezone-aware
timestamps. The composite index supports chronological pagination. Each line
belongs to an order and is keyed by its zero-based position. PostgreSQL enforces
the quantity and unit price bounds.

The application validates its database URL at startup and creates a lazy
SQLAlchemy engine. The session dependency closes each session and leaves commit
ownership to the future order service. Liveness reports whether the process can
respond. Database and Redis readiness are inspected through Compose.

```sh
uv run --locked --extra dev pytest -q
uv run --locked --extra dev ruff check .
uv run --locked --extra dev ruff format --check .
```

The tests run without PostgreSQL or Redis. To verify the migration round trip,
start a separate Compose project on a free port. Begin with a new project name
so its database volume starts empty. This PowerShell example uses port 55432:

```powershell
$env:POSTGRES_PORT = '55432'
$env:DATABASE_URL = 'postgresql+psycopg://orders:orders_local@127.0.0.1:55432/orders'
docker compose -p ctoc-m1-check up -d --wait postgres
uv run --locked --extra dev alembic upgrade head
uv run --locked --extra dev alembic check
uv run --locked --extra dev alembic downgrade base
uv run --locked --extra dev alembic upgrade head
uv run --locked --extra dev alembic current
docker compose -p ctoc-m1-check down --volumes
Remove-Item Env:POSTGRES_PORT, Env:DATABASE_URL
```

On POSIX shells, use `export POSTGRES_PORT=55432` and
`export DATABASE_URL='postgresql+psycopg://orders:orders_local@127.0.0.1:55432/orders'`
to set those values and `unset POSTGRES_PORT DATABASE_URL` to clear them. The
downgrade drops the order tables. Use these commands only against the disposable
project.
