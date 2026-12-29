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
ORDER = {
    **CREATE_BODY,
    "id": "ea468cd9-5482-4fba-a43d-b23b445001d2",
    "currency": "INR",
    "total_paise": 309700,
    "status": "PENDING",
    "created_at": "2026-12-29T10:00:00Z",
    "updated_at": "2026-12-29T10:00:00Z",
}


def example(data: object) -> dict[str, Any]:
    return {"content": {"application/json": {"example": {"data": data}}}}


HEALTH: Responses = {200: example({"status": "ok"}), 500: {"model": ErrorResponse}}
LIST_ORDERS: Responses = {200: example({"orders": [ORDER], "limit": 20, "offset": 0})}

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
UPDATED = {**ORDER, "updated_at": "2026-12-29T10:05:00Z"}
CHANGE_ORDER: Responses = {
    **GET_ORDER,
    **WRITE_ERRORS,
    200: example({**UPDATED, **EDIT_BODY, "total_paise": 79900}),
}
CANCEL_ORDER: Responses = {
    **GET_ORDER,
    **WRITE_ERRORS,
    200: example({**UPDATED, "status": "CANCELLED"}),
}
