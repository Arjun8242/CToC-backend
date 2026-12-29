from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)


class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CustomerInput(OrderInput):
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$"
        ),
    ]
    email: Annotated[EmailStr, Field(max_length=254)]


class ItemInput(OrderInput):
    model_config = ConfigDict(from_attributes=True)
    product: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00]+$"
        ),
    ]
    quantity: Annotated[int, Field(strict=True, ge=1, le=1000)]
    unit_price_paise: Annotated[int, Field(strict=True, ge=1, le=100_000_000)]


class CustomerEdit(OrderInput):
    customer: CustomerInput


class ItemsEdit(OrderInput):
    items: Annotated[list[ItemInput], Field(min_length=1, max_length=100)]


class OrderCreate(CustomerEdit, ItemsEdit):
    pass


class StatusChange(OrderInput):
    status: Literal["PAID", "SHIPPED"]


type OrderPatch = CustomerEdit | ItemsEdit | OrderCreate | StatusChange


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer: CustomerInput
    items: list[ItemInput]
    currency: Literal["INR"] = "INR"
    total_paise: int
    status: Literal["PENDING", "PAID", "SHIPPED", "CANCELLED"]
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_utc(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)


class OrderPage(BaseModel):
    orders: list[OrderResponse]
    limit: int
    offset: int
