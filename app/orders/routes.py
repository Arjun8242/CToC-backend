from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from sqlalchemy.orm import Session

from app.auth import require_api_key
from app.db import get_session
from app.errors import ApiError, ErrorResponse
from app.orders import service
from app.orders.schemas import OrderCreate, OrderPage, OrderResponse

router = APIRouter(
    prefix="/api/v1/orders",
    tags=["Orders"],
    dependencies=[Depends(require_api_key)],
    responses={
        401: {"model": ErrorResponse, "description": "A valid API key is required."},
        422: {"model": ErrorResponse, "description": "Request validation failed."},
        500: {"model": ErrorResponse, "description": "An unexpected error occurred."},
        503: {"model": ErrorResponse, "description": "The database is unavailable."},
    },
)
OrderSession = Annotated[Session, Depends(get_session)]


@router.post(
    "",
    status_code=201,
    responses={
        201: {
            "headers": {
                "Location": {
                    "description": "Path to the created order.",
                    "schema": {"type": "string"},
                }
            }
        }
    },
)
def create_order(
    payload: OrderCreate, session: OrderSession, request: Request, response: Response
) -> OrderResponse:
    order = service.create_order(session, payload)
    response.headers["Location"] = request.url_for("get_order", id=order.id).path
    return order


@router.get(
    "/{id}",
    responses={404: {"model": ErrorResponse, "description": "Order not found."}},
)
def get_order(
    order_id: Annotated[UUID, Path(alias="id")], session: OrderSession
) -> OrderResponse:
    order = service.get_order(session, order_id)
    if order is None:
        raise ApiError(404, "ORDER_NOT_FOUND", "Order not found.")
    return order


@router.get("")
def list_orders(
    session: OrderSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OrderPage:
    return service.list_orders(session, limit, offset)
