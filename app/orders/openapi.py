## OpenAPI Definitions for the Orders Module for swagger documentation

from typing import Any

from app.responses import ErrorResponse

type Responses = dict[int | str, dict[str, Any]]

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
        "headers": {
            "Idempotency-Replayed": {"schema": {"type": "boolean"}},
            "Location": {
                "description": "Path to the created order.",
                "schema": {"type": "string"},
            },
        }
    },
}

GET_ORDER: Responses = {404: {"model": ErrorResponse}}
CHANGE_ORDER: Responses = {**GET_ORDER, **WRITE_ERRORS}
