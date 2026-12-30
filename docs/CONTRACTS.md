# HTTP contract · v1

All order routes require `Authorization: Bearer <token>` using a server-issued JWT. A 401 includes `WWW-Authenticate: Bearer`. Use application/json for bodies. Paths below are relative to the deployed origin. All data and timestamps here are illustrative. Capture fresh examples for submission.

| Method and path | Input | Successful response |
|---|---|---|
| POST /api/v1/auth/token | None, public | 200 with `data.access_token`, `data.token_type` (bearer), `data.expires_in` (1800 seconds). Cache-Control is no-store. |
| GET /health | None, public | 200 with {"data":{"status":"ok"}} for process liveness |
| POST /api/v1/orders | Create body, optional Idempotency-Key | 201 wrapped Order, Location pointing to the detail route |
| GET /api/v1/orders/{id} | UUID | 200 wrapped Order |
| GET /api/v1/orders | limit 1–100, default 20. offset ≥0, default 0 | 200 wrapped page |
| PATCH /api/v1/orders/{id} | Edit or transition body | 200 updated Order |
| POST /api/v1/orders/{id}/cancel | No body | 200 cancelled Order |

Expose /docs and /openapi.json. Configure the Swagger HTTP bearer scheme so a reviewer can use Authorize. Use the current origin for requests.

## Create body

```json
{
  "customer": {"name": "Demo Buyer", "email": "buyer@example.com"},
  "items": [
    {"product": "Black tee", "quantity": 2, "unit_price_paise": 79900},
    {"product": "Denim jeans", "quantity": 1, "unit_price_paise": 149900}
  ]
}
```

## Order response

All successful API responses wrap the result in `data`. A list returns `{"data":{"orders":[],"limit":20,"offset":0}}` when empty.

```json
{
  "data": {
    "id": "ea468cd9-5482-4fba-a43d-b23b445001d2",
    "customer": {
      "name": "Demo Buyer",
      "email": "buyer@example.com"
    },
    "items": [
      {
        "product": "Black tee",
        "quantity": 2,
        "unit_price_paise": 79900
      },
      {
        "product": "Denim jeans",
        "quantity": 1,
        "unit_price_paise": 149900
      }
    ],
    "currency": "INR",
    "total_paise": 309700,
    "status": "PENDING",
    "created_at": "2026-12-29T10:00:00Z",
    "updated_at": "2026-12-29T10:00:00Z"
  }
}
```

A page contains orders, limit and offset. Return an empty orders array beyond the end. Sort by created_at descending then id descending. Preserve line order. Use UTC RFC 3339 timestamps.

## Validation and edits

- Require both customer fields. Trim names and products, allow 1–120 and 1–200 characters respectively. Validate email up to 254 characters. Require 1–100 lines.
- Quantity is a strict integer 1–1000. Unit price is a strict integer 1–100,000,000 paise. Reject booleans, floats and numeric strings. Reject unknown fields, explicit nulls and client-supplied derived fields.
- PATCH accepts either customer and/or items as complete replacements on PENDING orders, or status alone. Omitted fields stay unchanged. Reject empty patches, mixed edit/status payloads and partial nested objects with 422.
- Status input is PAID or SHIPPED. Cancellation uses its dedicated route. Recognized targets with illegal transitions return 409. Unknown or unsupported inputs return 422.

| Current | Edit | PATCH PAID | PATCH SHIPPED | Cancel |
|---|---|---|---|---|
| PENDING | 200 | 200 | 409 | 200 |
| PAID | 409 | 409 | 200 | 200 |
| SHIPPED | 409 | 409 | 409 | 409 |
| CANCELLED | 409 | 409 | 409 | 200 unchanged |

Examples of independent PATCH requests follow.

```json
{"items":[{"product":"Black tee","quantity":1,"unit_price_paise":79900}]}
```

```json
{"status":"PAID"}
```

## Errors and headers

```json
{"error":{"code":"INVALID_TRANSITION","fields":[]}}
```

Use the same envelope throughout. Validation fields contain `path` and Pydantic error `type` only. Never echo raw input. Document errors in OpenAPI.

| HTTP | Code | Meaning |
|---|---|---|
| 401 | UNAUTHORIZED | Missing, invalid or expired JWT |
| 404 | ORDER_NOT_FOUND | Valid UUID with no order |
| 409 | INVALID_TRANSITION / ORDER_LOCKED / IDEMPOTENCY_CONFLICT | Illegal state change, forbidden edit or same key with different create payload |
| 422 | VALIDATION_ERROR | Invalid input including malformed UUID or idempotency key |
| 429 | RATE_LIMITED | Write quota exhausted. Include Retry-After in seconds |
| 503 | SERVICE_UNAVAILABLE | Required database or write limiter unavailable |
| 500 | INTERNAL_ERROR | Unexpected error, sanitized response |

Each token starts a new session. List, mutations and idempotency keys are session-specific. Other sessions’ orders return 404. The write quota is shared.

For POST creation only, accept Idempotency-Key matching [A-Za-z0-9._:-]{1,128} in full. Without a key each successful request creates a new order. Replay the original 201 body and Location for an identical keyed retry, adding Idempotency-Replayed: true. GET returns current state even when the replay snapshot is older.
