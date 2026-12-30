from datetime import UTC, datetime
from uuid import UUID, uuid4

from psycopg.errors import UniqueViolation
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.errors import ApiError
from app.orders.models import CreateRequest, Order, OrderItem
from app.orders.rules import calculate_total, can_apply
from app.orders.schemas import (
    CustomerEdit,
    ItemsEdit,
    OrderCreate,
    OrderPage,
    OrderPatch,
    OrderResponse,
)


def build_items(payload: ItemsEdit) -> list[OrderItem]:
    return [
        OrderItem(position=position, **item.model_dump())
        for position, item in enumerate(payload.items)
    ]


def add_order(session: Session, demo_id: UUID, payload: OrderCreate) -> OrderResponse:
    now = datetime.now(UTC)
    order = Order(
        id=uuid4(),
        demo_id=demo_id,
        created_at=now,
        updated_at=now,
        customer_name=payload.customer.name,
        customer_email=payload.customer.email,
        total_paise=calculate_total(payload.items),
        status="PENDING",
        items=build_items(payload),
    )
    session.add(order)
    return OrderResponse.model_validate(order)


def replay(record: CreateRequest, payload: OrderCreate) -> OrderResponse:
    if record.payload != payload.model_dump(mode="json"):
        raise ApiError(409, "IDEMPOTENCY_CONFLICT")
    return OrderResponse.model_validate(record.response)


def create_order(
    session: Session, demo_id: UUID, payload: OrderCreate, key: str | None = None
) -> tuple[OrderResponse, bool]:
    if key is None:
        with session.begin():
            return add_order(session, demo_id, payload), False

    identity = (demo_id.hex, key)
    try:
        with session.begin():
            existing = session.get(CreateRequest, identity)
            if existing is not None:
                return replay(existing, payload), True

            order = add_order(session, demo_id, payload)
            # ORM execution writes pending orders and lines before the unique insert.
            session.execute(
                insert(CreateRequest).values(
                    store_id=demo_id.hex,
                    key=key,
                    order_id=order.id,
                    payload=payload.model_dump(mode="json"),
                    response=order.model_dump(mode="json"),
                )
            )
            return order, False
    except IntegrityError as exc:
        if (
            not isinstance(exc.orig, UniqueViolation)
            or exc.orig.diag.constraint_name != "pk_create_requests_store_key"
        ):
            raise
        # The losing transaction has rolled back, including its tentative order.
        with session.begin():
            winner = session.get(CreateRequest, identity)
            if winner is None:
                raise
            return replay(winner, payload), True


def get_order(session: Session, demo_id: UUID, order_id: UUID) -> OrderResponse | None:
    order = session.scalar(
        select(Order)
        .where(Order.demo_id == demo_id, Order.id == order_id)
        .options(joinedload(Order.items))
    )
    if order is None:
        return None
    return OrderResponse.model_validate(order)


def list_orders(session: Session, demo_id: UUID, limit: int, offset: int) -> OrderPage:
    if offset > 2**63 - 1:  # PostgreSQL's OFFSET accepts a signed BIGINT.
        return OrderPage(orders=[], limit=limit, offset=offset)
    orders = (
        session.scalars(
            select(Order)
            .where(Order.demo_id == demo_id)
            .options(joinedload(Order.items))
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(limit)
            .offset(offset)
        )
        .unique()
        .all()
    )
    return OrderPage(
        orders=[OrderResponse.model_validate(order) for order in orders],
        limit=limit,
        offset=offset,
    )


def change_order(
    session: Session,
    demo_id: UUID,
    order_id: UUID,
    action: str,
    payload: OrderPatch | None = None,
) -> OrderResponse:
    with session.begin():
        order = session.scalar(
            select(Order)
            .where(Order.demo_id == demo_id, Order.id == order_id)
            .with_for_update()
        )
        if order is None:
            raise ApiError(404, "ORDER_NOT_FOUND")
        if not can_apply(order.status, action):
            raise ApiError(
                409, "ORDER_LOCKED" if action == "EDIT" else "INVALID_TRANSITION"
            )
        if order.status == action:
            return OrderResponse.model_validate(order)

        if isinstance(payload, ItemsEdit):
            session.execute(delete(OrderItem).where(OrderItem.order_id == order_id))
            session.expire(order, ["items"])
            order.items = build_items(payload)
            order.total_paise = calculate_total(payload.items)
        if isinstance(payload, CustomerEdit):
            order.customer_name = payload.customer.name
            order.customer_email = payload.customer.email
        if action != "EDIT":
            order.status = action
        order.updated_at = datetime.now(UTC)
        response = OrderResponse.model_validate(order)
    return response
