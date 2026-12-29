from hmac import compare_digest
from typing import Annotated

from fastapi import Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.errors import ApiError

bearer = HTTPBearer(auto_error=False)


def require_bearer_token(
    request: Request,
    auth: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> None:
    expected = request.app.state.settings.api_key.get_secret_value()
    if auth is None or not compare_digest(auth.credentials.encode(), expected.encode()):
        raise ApiError(401, "UNAUTHORIZED")
