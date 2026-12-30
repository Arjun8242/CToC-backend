"""Synthetic Swagger examples and response metadata."""

from typing import Any

from app.responses import ErrorResponse

type Responses = dict[int | str, dict[str, Any]]

CREATE_BODY = {
    "customer": {"name": "Demo Buyer", "email": "buyer@example.com"},
    "items": [
        {"product": "Black tee", "quantity": 2, "unit_price_paise": 79900},
        {"product": "Denim jeans", "quantity": 1, "unit_price_paise": 149900},
    ],
}
EDIT_BODY = {
    "items": [{"product": "Black tee", "quantity": 1, "unit_price_paise": 79900}]
}
# Captured from the synthetic Render run in proof/live-examples.md.
ORDER = {
    **CREATE_BODY,
    "id": "a2739df6-da91-461b-bbe4-edb4907b1469",
    "currency": "INR",
    "total_paise": 309700,
    "status": "PENDING",
    "created_at": "2026-12-29T20:04:32.948042Z",
    "updated_at": "2026-12-29T20:04:32.948042Z",
}


def example(data: object) -> dict[str, Any]:
    return {"content": {"application/json": {"example": {"data": data}}}}


HEALTH: Responses = {200: example({"status": "ok"}), 500: {"model": ErrorResponse}}
LIST_ORDERS: Responses = {200: example({"orders": [ORDER], "limit": 1, "offset": 0})}

COMMON_ERRORS: Responses = {
    401: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}

WRITE_ERRORS: Responses = {
    409: {"model": ErrorResponse},
    429: {
        "model": ErrorResponse,
        "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
    },
}

CREATE_ORDER: Responses = {
    **WRITE_ERRORS,
    201: {
        **example(ORDER),
        "headers": {
            "Idempotency-Replayed": {"schema": {"type": "boolean"}},
            "Location": {
                "description": "Path to the created order.",
                "schema": {"type": "string"},
            },
        },
    },
}

GET_ORDER: Responses = {200: example(ORDER), 404: {"model": ErrorResponse}}
UPDATED = {
    **ORDER,
    **EDIT_BODY,
    "total_paise": 79900,
    "updated_at": "2026-12-29T20:04:33.390339Z",
}
CHANGE_ORDER: Responses = {**GET_ORDER, **WRITE_ERRORS, 200: example(UPDATED)}
CANCEL_ORDER: Responses = {
    **GET_ORDER,
    **WRITE_ERRORS,
    200: example(
        {**UPDATED, "status": "CANCELLED", "updated_at": "2026-12-29T20:04:33.507399Z"}
    ),
}
