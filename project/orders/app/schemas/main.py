import uuid
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class OrderItemIn(BaseModel):
    product_id: int = Field(...)
    qty: int = Field(..., ge=1, le=1000)

class OrderIn(BaseModel):
    customer: str = Field(...,min_length=1, max_length=50)
    items:list[OrderItemIn] = Field(..., min_length=1, max_length=100)

class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes = True)

    product_id: int = Field(...)
    name: str|None = None
    qty: int = Field(..., ge=1, le=1000)
    price:Decimal|None = None

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(...)
    customer: str = Field(...,min_length=1, max_length=150)
    status: str = Field(...,min_length=1, max_length=50)
    total: Decimal = Field(..., ge=0)
    currency: str = Field(default="RUB", min_length=3, max_length=3)
    saga: list[str] = Field(default_factory=list)

    payment_id: UUID | None = None
    provider_payment_id: str | None = None
    payment_status: str = Field(default="none", min_length=1, max_length=32)
    payment_provider: str = Field(default="sandbox", min_length=1, max_length=32)
    payment_error: str | None = None
    paid_at: datetime | None = None
    refund_id: str | None = None
    refunded_at: datetime | None = None

    items:list[OrderItemOut] = Field(default_factory=list, max_length=100)
