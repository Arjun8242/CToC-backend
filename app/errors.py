import logging
from collections.abc import Iterable, Mapping
from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.responses import ErrorDetails, ErrorField, ErrorResponse

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, *, headers: Mapping[str, str] | None = None
    ):
        super().__init__(code)
        self.status = status
        self.code = code
        self.headers = headers


def error_response(
    status: int,
    code: str,
    *,
    fields: Iterable[ErrorField] = (),
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetails(code=code, fields=list(fields)))
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


async def handle_api_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, ApiError):
        raise exc
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else exc.headers
    return error_response(exc.status, exc.code, headers=headers)


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    fields: list[ErrorField] = []
    for error in exc.errors():
        kind = error["type"]
        path = error["loc"]
        # An extra key is caller input. Report the containing object.
        if kind in {"extra_forbidden", "json_invalid"}:
            path = path[:-1]
        fields.append(
            ErrorField(
                path=".".join(map(str, path)),
                type=kind,
            )
        )
    return error_response(422, "VALIDATION_ERROR", fields=fields)


async def handle_http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, HTTPException):
        raise exc
    return error_response(
        exc.status_code, HTTPStatus(exc.status_code).name, headers=exc.headers
    )


async def handle_database_unavailable(request: Request, exc: Exception) -> JSONResponse:
    return error_response(503, "SERVICE_UNAVAILABLE")


async def handle_unexpected_error(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    try:
        return await call_next(request)
    except Exception:
        logger.error("Unexpected error while handling an API request")
        return error_response(500, "INTERNAL_ERROR")
