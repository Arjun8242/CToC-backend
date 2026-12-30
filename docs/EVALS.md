# Verification matrix

Run pure unit tests without infrastructure. For integration tests use the real PostgreSQL constraints and Redis expiry behavior. Use separate database sessions and synchronized starts for races. Set a high test quota outside limiter tests. Each test must be independent.

| ID | Exercise | Expected evidence |
|---|---|---|
| E01 | Unit test sample total, one paisa and maximum allowed basket | 309700, 1 and 10000000000000 paise respectively |
| E02 | Parametrize blank product, bad email, empty or 101 lines, quantity 0, negative price, float, boolean, unknown field and client total | 422 with useful field paths and no persisted rows |
| E03 | Missing, expired and incorrect JWT on each order route | 401, no changes. Swagger, token issuance and health open. Sessions isolate reads, edits, cancellation and retries |
| E04 | Create then read using Location | 201 then 200. Same ID, customer, line order, total, UTC times and PENDING |
| E05 | List tied timestamps, limit and offset, empty page, absent UUID and malformed UUID | Stable ordering, bounded page, 200 empty, 404 and 422 respectively |
| E06 | Unit test every cell of the contract state table. Exercise both valid paths via HTTP | Correct statuses and persisted states. Reject mixed, empty and null patches |
| E07 | Replace two lines with one, then edit only customer | Total 79900, no stale lines, unchanged created_at, preserved items |
| E08 | Cancel twice. Race shipping against cancellation on a paid order | Repeated cancel preserves timestamp. Race produces one 200 and one 409. Final state matches winner |
| E09 | Force failure after order flush or after old lines are deleted | No partial create. Failed edit leaves original lines and total intact |
| E10 | Replay with reordered JSON object keys after cancellation | Original 201 snapshot and replay header. GET still reports CANCELLED |
| E11 | Retry changed quantity with same key. Try two unkeyed creates | 409 for mismatch. Two distinct unkeyed orders |
| E12 | Release eight identical keyed creates together. Repeat with two different payloads sharing a fresh key | One committed order and request record per key, no orphan lines. Identical callers get same ID. Conflicting payload gets 409 |
| E13 | Abort first keyed transaction before commit, then retry. Test invalid or oversized keys | Retry succeeds exactly once. Invalid keys return 422 |
| E14 | Set test quota 2 per short window. Use mixed writes, read, third write, retry after expiry. Stop test Redis | 429 with positive Retry-After, then recovery. Reads remain available during outage. Writes return 503 |
| E15 | Fresh install, migrations, full tests, lint, Docker startup and Swagger inspection | Reproducible commands. Each route has schemas, auth where needed, examples and documented errors |
| E16 | Run every route on the public deployment with synthetic data | Save redacted actual request and response pairs with timestamps, HTTP status and live host |
| E17 | Run the bounded quota demonstration against the authorized deployment | Show success, 429, Retry-After and recovery. Save sanitized output |

For E12 explicitly test the unique-constraint losing path by synchronizing both requests after the lookup miss. Avoid an outer test transaction that conceals commits from other connections. Regression tests should assert database state as well as HTTP responses.
