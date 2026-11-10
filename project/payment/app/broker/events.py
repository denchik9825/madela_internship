import logging
import uuid
from datetime import datetime
from decimal import Decimal

from app.broker.publisher import publish
from app.models.payment import Payment

log = logging.getLogger("payment.broker.events")

STATUS_TO_ROUTING_KEY = {
    "pending": "payment.pending",
    "succeeded": "payment.succeeded",
    "failed": "payment.failed",
    "refunded": "payment.refunded",
}


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def build_payment_event(payment: Payment) -> tuple[str, dict]:
    routing_key = STATUS_TO_ROUTING_KEY.get(payment.status)
    if routing_key is None:
        raise ValueError(f"cannot publish payment in status {payment.status!r}")

    payload = {
        "user_id": str(payment.user_id),
        "order_id": payment.order_id,
        "tg_chat_id": payment.tg_chat_id,
        "payment_id": str(payment.id),
        "status": payment.status,
        "provider": payment.provider,
        "provider_payment_id": payment.provider_payment_id,
        "amount": str(payment.amount),
        "currency": payment.currency,
    }

    if payment.status == "succeeded":
        payload["paid_at"] = _iso(payment.paid_at)
    elif payment.status == "pending":
        payload["confirmation_url"] = payment.confirmation_url
    elif payment.status == "failed":
        payload["failure_reason"] = payment.failure_reason
    elif payment.status == "refunded":
        payload["provider_refund_id"] = payment.provider_refund_id
        payload["refunded_at"] = _iso(payment.refunded_at)

    return routing_key, payload


async def publish_payment_event(payment: Payment) -> None:
    routing_key, payload = build_payment_event(payment)
    await publish(routing_key, payload)
    log.info(
        "published %s for order=%s payment=%s",
        routing_key,
        payment.order_id,
        payment.id,
    )


async def publish_rejected(
    order_id: int,
    user_id: uuid.UUID|None,
    tg_chat_id: str|None,
    reason: str,
    amount: Decimal | str | None = None,
    currency: str | None = None,
) -> None:
    """Ответ на payment.process, который не удалось даже начать."""
    payload = {
        "order_id": order_id,
        "user_id": user_id,
        "tg_chat_id": tg_chat_id,
        "payment_id": None,
        "status": "failed",
        "provider": None,
        "provider_payment_id": None,
        "amount": str(amount) if amount is not None else None,
        "currency": currency,
        "failure_reason": reason[:500],
    }
    await publish("payment.failed", payload)
    log.warning("published payment.failed for order=%s: %s", order_id, reason)
