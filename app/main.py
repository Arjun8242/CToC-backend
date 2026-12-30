from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError
from sqlalchemy.orm import sessionmaker
from starlette.exceptions import HTTPException

from app.auth import router as auth_router
from app.config import Settings
from app.db import make_engine
from app.errors import (
    ApiError,
    handle_api_error,
    handle_database_unavailable,
    handle_http_error,
    handle_unexpected_error,
    handle_validation_error,
)
from app.limiter import make_redis
from app.orders.openapi import HEALTH
from app.orders.routes import router as orders_router
from app.responses import ApiResponse


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = Settings.model_validate({})
    engine = make_engine(settings)
    app.state.settings = settings
    app.state.redis = make_redis(settings)
    app.state.session_factory = sessionmaker(bind=engine)
    try:
        yield
    finally:
        app.state.redis.close()
        engine.dispose()


app = FastAPI(
    title="Code To Couture Orders",
    version="0.1.0",
    description="Start with POST /api/v1/auth/token. Paste data.access_token into Authorize, then create an order. Each token gets a separate 30-minute demo.",
    lifespan=lifespan,
)
app.include_router(auth_router)
app.include_router(orders_router)
app.middleware("http")(handle_unexpected_error)
app.add_exception_handler(ApiError, handle_api_error)
app.add_exception_handler(RequestValidationError, handle_validation_error)
app.add_exception_handler(HTTPException, handle_http_error)
for error in (OperationalError, InterfaceError, TimeoutError):
    app.add_exception_handler(error, handle_database_unavailable)


@app.get(
    "/health",
    summary="Check process liveness",
    responses=HEALTH,
)
def health() -> ApiResponse[dict[str, Literal["ok"]]]:
    return ApiResponse(data={"status": "ok"})
