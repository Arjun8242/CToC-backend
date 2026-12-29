from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orders.models import Order, OrderItem
from app.orders.rules import calculate_total
from app.orders.schemas import (
    CustomerInput,
    ItemInput,
    OrderCreate,
    OrderPage,
    OrderResponse,
)


def build_order_response(order: Order, items: Sequence[OrderItem]) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        customer=CustomerInput(name=order.customer_name, email=order.customer_email),
        items=[
            ItemInput(
                product=item.product,
                quantity=item.quantity,
                unit_price_paise=item.unit_price_paise,
            )
            for item in items
        ],
        total_paise=order.total_paise,
        status=order.status,
        created_at=order.created_at.astimezone(UTC),
        updated_at=order.updated_at.astimezone(UTC),
    )


def create_order(session: Session, payload: OrderCreate) -> OrderResponse:
    with session.begin():
        order = Order(
            customer_name=payload.customer.name,
            customer_email=payload.customer.email,
            total_paise=calculate_total(payload.items),
            status="PENDING",
        )
        session.add(order)
        session.flush()
        items = [
            OrderItem(order_id=order.id, position=position, **item.model_dump())
            for position, item in enumerate(payload.items)
        ]
        session.add_all(items)
        session.flush()
        response = build_order_response(order, items)
    return response


def get_order(session: Session, order_id: UUID) -> OrderResponse | None:
    order = session.get(Order, order_id)
    if order is None:
        return None
    items = session.scalars(
        select(OrderItem)
        .where(OrderItem.order_id == order_id)
        .order_by(OrderItem.position)
    ).all()
    return build_order_response(order, items)


def list_orders(session: Session, limit: int, offset: int) -> OrderPage:
    if offset > 2**63 - 1:  # PostgreSQL's OFFSET accepts a signed BIGINT.
        return OrderPage(orders=[], limit=limit, offset=offset)
    orders = session.scalars(
        select(Order)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    items_by_order: dict[UUID, list[OrderItem]] = defaultdict(list)
    if orders:
        items = session.scalars(
            select(OrderItem)
            .where(OrderItem.order_id.in_([order.id for order in orders]))
            .order_by(OrderItem.order_id, OrderItem.position)
        )
        for item in items:
            items_by_order[item.order_id].append(item)
    return OrderPage(
        orders=[
            build_order_response(order, items_by_order[order.id]) for order in orders
        ],
        limit=limit,
        offset=offset,
    )
