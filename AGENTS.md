# Codex instructions for Code To Couture

Build Part 1 of the Backend Developer assignment. The product is a small REST API for managing orders. The reviewer should be able to run it locally, exercise every operation on a public deployment and understand your choices from the README.

## Before editing

1. Inspect the working tree, existing instructions, dependencies and tests. Preserve unrelated changes. For a fresh repo use the stack below. If an existing app has a different stack, reuse it where practical and document the mapping.
2. Read [requirements](docs/PRD.md), [HTTP contract](docs/CONTRACTS.md), [persistence design](docs/ARCHITECTURE.md), [milestones](docs/PLAN.md), [verification cases](docs/EVALS.md) and [delivery checklist](docs/DELIVERY.md).
3. Follow the user's requested milestone range. For an unrestricted build, implement M1 through M5 in order, then complete authorized deployment and verification steps in M6. Keep moving through independent work when a service is unavailable. Report specific blockers.

## Engineering rules

- Default to Python 3.12, FastAPI, synchronous SQLAlchemy 2 with psycopg 3, Alembic, PostgreSQL, Pydantic 2 and pytest. Use Redis for the write limiter. Prefer a single deployable application.
- Keep HTTP parsing, business rules and transaction ownership distinct. Use plain functions where sufficient. Keep database I/O in synchronous handlers or dependencies.
- Use integer paise throughout. Reject client totals. Enforce the state machine in one place. Execute read-check-write changes under a database row lock. Never rely on a process-local mutex for correctness.
- Validate configuration at startup. Commit only placeholder configuration. Exclude secrets, raw credentials, customer data and sensitive headers from logs, screenshots, examples and git. Use synthetic demo data.
- Generate OpenAPI from the actual routes. Create a real README while implementing. Record working commands, decisions, limitations and proof as they become available.
- Keep Part 2 separate. Do not add a Shopify client, webhook worker, user registration, payment processing or UI.
- Keep the core deliverable working before adding bonuses. If requirements change, update the relevant contracts, tests and README together.

## Definition of done

For each milestone run its checks, inspect the diff and fix regressions. Mark completed entries in docs/PLAN.md with commands and results. Keep skipped and failed checks visible. Never claim a live URL, a test result, a recording or a captured response without evidence. Use isolated test resources. Never reset a shared database. Do not publish, spend money or submit the application without authorization.

End your report with what changed, commands run, results, outstanding work and one short explanation of the most important design decision for Arjun's walkthrough.
