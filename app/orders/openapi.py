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

CREATE_ORDER: Responses = {
    201: {
        "headers": {
            "Location": {
                "description": "Path to the created order.",
                "schema": {"type": "string"},
            }
        }
    }
}

GET_ORDER: Responses = {404: {"model": ErrorResponse}}
CHANGE_ORDER: Responses = {**GET_ORDER, 409: {"model": ErrorResponse}}
