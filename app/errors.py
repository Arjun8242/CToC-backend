import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ErrorField(BaseModel):
    path: str
    message: str


class ErrorDetails(BaseModel):
    code: str
    message: str
    fields: list[ErrorField] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorDetails


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


VALIDATION_MESSAGES = {
    "missing": "This field is required.",
    "extra_forbidden": "Unknown fields are not allowed.",
    "string_type": "Expected a string.",
    "string_too_short": "Text is too short.",
    "string_too_long": "Text is too long.",
    "string_pattern_mismatch": "Text contains an invalid character.",
    "list_type": "Expected an array.",
    "too_short": "Provide at least one item.",
    "too_long": "Provide at most 100 items.",
    "int_type": "Expected an integer.",
    "int_parsing": "Expected an integer.",
    "greater_than_equal": "Value is below the minimum.",
    "less_than_equal": "Value exceeds the maximum.",
    "uuid_parsing": "Expected a valid UUID.",
    "json_invalid": "Expected valid JSON.",
    "value_error": "Expected a valid email address.",
}


def error_response(status, code, message, *, fields=(), headers=None):
    body = ErrorResponse(
        error=ErrorDetails(code=code, message=message, fields=list(fields))
    )
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


async def handle_api_error(request: Request, exc: ApiError):
    return error_response(exc.status, exc.code, str(exc))


async def handle_validation_error(request: Request, exc: RequestValidationError):
    fields = []
    for error in exc.errors():
        kind = error["type"]
        path = error["loc"]
        # An extra key is caller input. Report the containing object.
        if kind in {"extra_forbidden", "json_invalid"}:
            path = path[:-1]
        fields.append(
            ErrorField(
                path=".".join(map(str, path)),
                message=VALIDATION_MESSAGES.get(kind, "Invalid value."),
            )
        )
    return error_response(
        422, "VALIDATION_ERROR", "Request validation failed.", fields=fields
    )


async def handle_http_error(request: Request, exc: HTTPException):
    code, message = {
        404: ("NOT_FOUND", "Resource not found."),
        405: ("METHOD_NOT_ALLOWED", "Method not allowed."),
    }.get(exc.status_code, ("HTTP_ERROR", "The request could not be completed."))
    return error_response(exc.status_code, code, message, headers=exc.headers)


async def handle_database_unavailable(request: Request, exc: Exception):
    return error_response(503, "SERVICE_UNAVAILABLE", "The database is unavailable.")


async def handle_unexpected_error(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        logger.error("Unexpected error while handling an API request")
        return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")
