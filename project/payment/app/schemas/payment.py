import uuid
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PaymentCreate(BaseModel):
    user_id: uuid.UUID = Field(...)
    tg_chat_id: str|None = Field(...)
    order_id: int = Field(..., ge=1)
    customer: str = Field(..., min_length=1, max_length=150)
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    currency: str = Field("RUB", pattern=r"^[A-Za-z]{3}$")

    # Не хранятся в БД: передаются в шлюз один раз при создании платежа.
    description: str | None = Field(None, max_length=500)
    payment_method: str | None = Field(None, max_length=100)
    return_url: str | None = Field(None, max_length=1024)

    @field_validator("currency")
    @classmethod
    def _normalize_currency(cls, value: str) -> str:
        return value.upper()


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: int
    customer: str
    amount: Decimal
    currency: str
    status: str
    provider: str
    provider_payment_id: str | None
    confirmation_url: str | None
    failure_reason: str | None
    provider_refund_id: str | None
    paid_at: datetime | None
    refunded_at: datetime | None
    created_at: datetime
    updated_at: datetime
