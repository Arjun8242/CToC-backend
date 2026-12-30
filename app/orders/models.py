from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED')",
            name="ck_orders_status",
        ),
        CheckConstraint("total_paise > 0", name="ck_orders_total_positive"),
        Index("ix_orders_created_at_id", "created_at", "id"),
        Index("ix_orders_demo_page", "demo_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    demo_id: Mapped[UUID | None]
    items: Mapped[list["OrderItem"]] = relationship(
        order_by="OrderItem.position", lazy="selectin"
    )
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_email: Mapped[str] = mapped_column(String(254))
    status: Mapped[str] = mapped_column(String(9))
    total_paise: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def customer(self) -> dict[str, str]:
        return {"name": self.customer_name, "email": self.customer_email}


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("position BETWEEN 0 AND 99", name="ck_order_items_position"),
        CheckConstraint("quantity BETWEEN 1 AND 1000", name="ck_order_items_quantity"),
        CheckConstraint(
            "unit_price_paise BETWEEN 1 AND 100000000", name="ck_order_items_unit_price"
        ),
    )

    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    product: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int]
    unit_price_paise: Mapped[int]


class CreateRequest(Base):
    __tablename__ = "create_requests"
    __table_args__ = (
        PrimaryKeyConstraint("store_id", "key", name="pk_create_requests_store_key"),
    )

    store_id: Mapped[str] = mapped_column(String(64))
    key: Mapped[str] = mapped_column(String(128))
    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    payload: Mapped[dict[str, object]] = mapped_column(JSONB)
    response: Mapped[dict[str, object]] = mapped_column(JSONB)
