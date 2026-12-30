from time import time
from typing import Annotated, Literal
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Request, Response, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.errors import ApiError
from app.responses import ApiResponse, ErrorResponse

router = APIRouter(tags=["Demo access"])
bearer = HTTPBearer(
    auto_error=False,
    bearerFormat="JWT",
    description="Paste data.access_token from POST /api/v1/auth/token.",
)
LIFETIME = 1800


class AccessToken(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = LIFETIME


@router.post(
    "/api/v1/auth/token",
    summary="Start a private 30-minute demo",
    responses={500: {"model": ErrorResponse}},
)
def issue_token(request: Request, response: Response) -> ApiResponse[AccessToken]:
    """Select Try it out and Execute. Copy data.access_token into Authorize.
    Each token opens an empty session. Use synthetic data only.
    """
    now = int(time())
    token = jwt.encode(
        {"sub": str(uuid4()), "iat": now, "exp": now + LIFETIME},
        request.app.state.settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=AccessToken(access_token=token))


def require_bearer_token(
    request: Request,
    auth: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> UUID:
    if auth is None:
        raise ApiError(401, "UNAUTHORIZED")
    try:
        claims = jwt.decode(
            auth.credentials,
            request.app.state.settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise ApiError(401, "UNAUTHORIZED") from None
