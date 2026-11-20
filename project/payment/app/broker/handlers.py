import json
import logging
import uuid

from app.gateway.base import (
    GatewayDeclinedError,
    GatewayError,
    GatewayRejectedError,
    GatewayUnavailableError,
)
from app.models.payment import Payment
from pydantic import ValidationError

from app.broker.events import (
    publish_payment_event,
    publish_refund_failed,
    publish_rejected,
)
from app.database.main import async_session
from app.gateway.factory import build_gateway
from app.schemas.payment import PaymentCreate
from app.services.payments import (
    IdempotencyConflictError,
    PaymentNotFoundError,
    PaymentService,
    PaymentStateError,
)

log = logging.getLogger("payment.broker.handlers")

PAYMENT_PROCESS = "payment.process"
PAYMENT_REFUND = "payment.refund"


async def on_payment_event(message) -> None:
    # reject_on_redelivered: после повторной доставки сбойное сообщение
    # не крутится в очереди бесконечно.
    async with message.process(requeue=True):
        routing_key = message.routing_key or ""
        if routing_key != PAYMENT_PROCESS:
            # Очередь привязана только к payment.process; сюда попадать не должно.
            log.warning("unexpected routing key %s, message dropped", routing_key)
            return

        try:
            body = json.loads(message.body.decode())
        except (UnicodeDecodeError, json.JSONDecodeError):
            log.warning("bad JSON in %s, message dropped", PAYMENT_PROCESS)
            return

        if not isinstance(body, dict):
            log.warning("non-object body in %s, message dropped", PAYMENT_PROCESS)
            return

        order_id = body.get("order_id")
        if not isinstance(order_id, int) or order_id < 1:
            # Без order_id ответить некому: событие не с чем коррелировать.
            log.warning("no valid order_id in %s: %r", PAYMENT_PROCESS, body)
            return

        idempotency_key = body.get("idempotency_key")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            await publish_rejected(
                order_id,
                body.get("user_id"),
                body.get("tg_chat_id"),
                "invalid payment request: idempotency_key is required",
                body.get("amount"),
                body.get("currency"),
            )
            return

        try:
            payload = PaymentCreate.model_validate(body)
        except ValidationError as exc:
            reason = "; ".join(
                f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
                for error in exc.errors()
            )
            await publish_rejected(
                order_id,
                body["user_id"],
                body["tg_chat_id"],
                f"invalid payment request: {reason}",
                body.get("amount"),
                body.get("currency"),
            )
            return

        try:
            async with async_session() as session:
                service = PaymentService(session, build_gateway())
                payment, _created = await service.create(payload, idempotency_key)
                # Публикуем и при replay: Orders мог не получить прошлый ответ.
                await publish_payment_event(payment)
        except IdempotencyConflictError as exc:
            await publish_rejected(
                order_id,payload.user_id, payload.tg_chat_id, str(exc), payload.amount, payload.currency
            )
        except Exception:
            # Транзиентная ошибка: сообщение вернётся в очередь и повторится.
            log.exception("payment.process failed for order %s", order_id)
            raise


async def on_refund_event(message) -> None:
    """Команда orders: вернуть деньги по payment_id."""
    async with message.process(requeue=True):
        routing_key = message.routing_key or ""
        if routing_key != PAYMENT_REFUND:
            log.warning("unexpected routing key %s, message dropped", routing_key)
            return

        try:
            body = json.loads(message.body.decode())
        except (UnicodeDecodeError, json.JSONDecodeError):
            log.warning("bad JSON in %s, message dropped", PAYMENT_REFUND)
            return

        if not isinstance(body, dict):
            log.warning("non-object body in %s, message dropped", PAYMENT_REFUND)
            return

        order_id = body.get("order_id")
        if not isinstance(order_id, int) or order_id < 1:
            log.warning("no valid order_id in %s: %r", PAYMENT_REFUND, body)
            return

        raw_payment_id = body.get("payment_id")
        try:
            payment_id = uuid.UUID(str(raw_payment_id))
        except (TypeError, ValueError, AttributeError):
            await publish_refund_failed(
                order_id=order_id,
                reason=f"invalid payment_id: {raw_payment_id!r}",
            )
            return

        try:
            async with async_session() as session:
                service = PaymentService(session, build_gateway())
                payment, _changed = await service.refund(payment_id)

                # Публикуем и при changed=False: orders мог не получить
                # прошлое payment.refunded и продолжает ждать.
                await publish_payment_event(payment)
        except (
            PaymentNotFoundError,
            PaymentStateError,
            GatewayDeclinedError,
            GatewayRejectedError,
        ) as exc:
            log.warning(
                "refund rejected for order %s payment %s: %s",
                order_id, payment_id, exc,
            )
            await publish_refund_failed(
                order_id=order_id,
                payment_id=payment_id,
                reason=str(exc),
            )
        except GatewayUnavailableError:
            # Транзиентная ошибка шлюза: возвращаем сообщение в очередь.
            log.exception("refund temporarily unavailable for order %s", order_id)
            raise
        except GatewayError as exc:
            log.exception(
                "refund failed for order %s payment %s", order_id, payment_id
            )
            await publish_refund_failed(
                order_id=order_id,
                payment_id=payment_id,
                reason=str(exc),
            )
        except Exception:
            log.exception("payment.refund failed for order %s", order_id)
            raise
