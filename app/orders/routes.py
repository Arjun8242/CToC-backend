from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, Query, Request, Response
from sqlalchemy.orm import Session

from app.auth import require_bearer_token
from app.db import get_session
from app.errors import ApiError
from app.limiter import limit_writes
from app.orders import openapi, service
from app.orders.schemas import (
    OrderCreate,
    OrderPage,
    OrderPatch,
    OrderResponse,
    StatusChange,
)
from app.responses import ApiResponse

router = APIRouter(
    prefix="/api/v1/orders",
    tags=["Orders"],
    dependencies=[Depends(require_bearer_token), Depends(limit_writes)],
    responses=openapi.COMMON_ERRORS,
)

DemoId = Annotated[UUID, Depends(require_bearer_token)]
OrderSession = Annotated[Session, Depends(get_session)]


@router.post("", status_code=201, responses=openapi.CREATE_ORDER)
def create_order(
    payload: Annotated[OrderCreate, Body(examples=[openapi.CREATE_BODY])],
    session: OrderSession,
    demo_id: DemoId,
    request: Request,
    response: Response,
    idempotency_key: Annotated[
        str | None, Header(pattern=r"^[A-Za-z0-9._:-]{1,128}$")
    ] = None,
) -> ApiResponse[OrderResponse]:
    order, replayed = service.create_order(session, demo_id, payload, idempotency_key)
    if replayed:
        response.headers["Idempotency-Replayed"] = "true"
    response.headers["Location"] = request.url_for("get_order", id=order.id).path
    return ApiResponse(data=order)


@router.get("/{id}", responses=openapi.GET_ORDER)
def get_order(
    id: UUID, session: OrderSession, demo_id: DemoId
) -> ApiResponse[OrderResponse]:
    order = service.get_order(session, demo_id, id)
    if order is None:
        raise ApiError(404, "ORDER_NOT_FOUND")
    return ApiResponse(data=order)


@router.get("", responses=openapi.LIST_ORDERS)
def list_orders(
    session: OrderSession,
    demo_id: DemoId,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[OrderPage]:
    page = service.list_orders(session, demo_id, limit, offset)
    return ApiResponse(data=page)


@router.patch("/{id}", responses=openapi.CHANGE_ORDER)
def update_order(
    id: UUID,
    payload: Annotated[
        OrderPatch,
        Body(examples=[openapi.EDIT_BODY, {"status": "PAID"}, {"status": "SHIPPED"}]),
    ],
    session: OrderSession,
    demo_id: DemoId,
) -> ApiResponse[OrderResponse]:
    action = payload.status if isinstance(payload, StatusChange) else "EDIT"
    return ApiResponse(data=service.change_order(session, demo_id, id, action, payload))


@router.post("/{id}/cancel", responses=openapi.CANCEL_ORDER)
def cancel_order(
    id: UUID, session: OrderSession, demo_id: DemoId
) -> ApiResponse[OrderResponse]:
    return ApiResponse(data=service.change_order(session, demo_id, id, "CANCELLED"))
