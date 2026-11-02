import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.broker.events import publish_payment_event
from app.database.main import get_db
from app.gateway.base import (
    GatewayDeclinedError,
    GatewayError,
    GatewayRejectedError,
    GatewayUnavailableError,
    PaymentGateway,
)
from app.gateway.factory import build_gateway
from app.schemas.payment import PaymentCreate, PaymentOut
from app.services.payments import (
    IdempotencyConflictError,
    PaymentNotFoundError,
    PaymentService,
    PaymentStateError,
)

api_router = APIRouter(prefix="/payments", tags=["payments"])

log = logging.getLogger(__name__)

_gateway: PaymentGateway | None = None


def get_gateway() -> PaymentGateway:
    global _gateway
    if _gateway is None:
        _gateway = build_gateway()
    return _gateway


def _service(
    session: Annotated[AsyncSession, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_gateway)],
) -> PaymentService:
    return PaymentService(session, gateway)


@api_router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
async def create_payment(
    payload: PaymentCreate,
    response: Response,
    idempotency_key: Annotated[
        str, Header(alias="Idempotency-Key", min_length=1, max_length=200)
    ],
    service: Annotated[PaymentService, Depends(_service)],
) -> PaymentOut:
    try:
        payment, created = await service.create(payload, idempotency_key)
    except IdempotencyConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    if not created:
        # Повтор с тем же ключом и телом: ресурс уже существует.
        response.status_code = status.HTTP_200_OK
        response.headers["Idempotent-Replayed"] = "true"
    else:
        await _publish_event(payment)

    return payment


@api_router.get("/{payment_id}", response_model=PaymentOut)
async def get_payment(
    payment_id: UUID,
    service: Annotated[PaymentService, Depends(_service)],
) -> PaymentOut:
    try:
        return await service.get(payment_id)
    except PaymentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@api_router.post("/{payment_id}/refund", response_model=PaymentOut)
async def refund_payment(
    payment_id: UUID,
    service: Annotated[PaymentService, Depends(_service)],
) -> PaymentOut:
    try:
        payment, changed = await service.refund(payment_id)
    except PaymentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PaymentStateError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except GatewayDeclinedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except GatewayUnavailableError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except GatewayRejectedError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except GatewayError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    if changed:
        await _publish_event(payment)
    return payment


async def _publish_event(payment) -> None:
    """Событие не должно ломать уже сохранённый платёж (outbox появится позже)."""
    try:
        await publish_payment_event(payment)
    except Exception:
        log.exception("failed to publish event for payment %s", payment.id)
