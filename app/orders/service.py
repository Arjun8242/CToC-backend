from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orders.models import Order, OrderItem
from app.orders.rules import calculate_total
from app.orders.schemas import OrderCreate, OrderPage, OrderResponse


def create_order(session: Session, payload: OrderCreate) -> OrderResponse:
    with session.begin():
        now = datetime.now(UTC)
        order = Order(
            id=uuid4(),
            created_at=now,
            updated_at=now,
            customer_name=payload.customer.name,
            customer_email=payload.customer.email,
            total_paise=calculate_total(payload.items),
            status="PENDING",
            items=[
                OrderItem(position=position, **item.model_dump())
                for position, item in enumerate(payload.items)
            ],
        )
        session.add(order)
        response = OrderResponse.model_validate(order)
    return response


def get_order(session: Session, order_id: UUID) -> OrderResponse | None:
    order = session.get(Order, order_id)
    if order is None:
        return None
    return OrderResponse.model_validate(order)


def list_orders(session: Session, limit: int, offset: int) -> OrderPage:
    if offset > 2**63 - 1:  # PostgreSQL's OFFSET accepts a signed BIGINT.
        return OrderPage(orders=[], limit=limit, offset=offset)
    orders = session.scalars(
        select(Order)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return OrderPage(
        orders=[OrderResponse.model_validate(order) for order in orders],
        limit=limit,
        offset=offset,
    )
