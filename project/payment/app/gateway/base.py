import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal, Protocol

PaymentResultStatus = Literal["succeeded", "failed", "pending"]


class GatewayError(Exception):
    """Базовая ошибка платёжного шлюза."""


class GatewayUnavailableError(GatewayError):
    """Сеть/5xx/429 — имеет смысл повторить."""


class GatewayDeclinedError(GatewayError):
    """Шлюз отклонил платёж (card_declined и т.п.) — повторять бесполезно."""


class GatewayRejectedError(GatewayError):
    """Некорректный запрос или конфигурация (4xx, кроме 402)."""


@dataclass(slots=True)
class ChargeRequest:
    user_id: uuid.UUID
    tg_chat_id: str|None
    payment_id: uuid.UUID
    amount: Decimal
    currency: str
    customer: str
    description: str | None = None
    payment_method: str | None = None
    return_url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ChargeResult:
    status: PaymentResultStatus
    provider_payment_id: str
    failure_reason: str | None = None
    confirmation_url: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class RefundResult:
    provider_refund_id: str
    status: str = "refunded"
    raw: dict[str, Any] = field(default_factory=dict)


class PaymentGateway(Protocol):
    name: str

    async def charge(self, request: ChargeRequest) -> ChargeResult: ...

    async def refund(
        self, provider_payment_id: str, amount: Decimal, currency: str
    ) -> RefundResult: ...

    async def get_status(self, provider_payment_id: str) -> ChargeResult: ...
