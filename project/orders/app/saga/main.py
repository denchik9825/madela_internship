import logging
import asyncio
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from app.schemas.main import OrderOut
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.broker.handlers import _discard, _register, _wait_for
from app.broker.publisher import publish
from app.models.orders import Order

log= logging.getLogger("Saga-log")
WAIT_TIMEOUT = 30


def _parse_dt(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.now(timezone.utc)


async def refund_via_broker(
    session: AsyncSession,
    order: Order,
    idempotency_key: str | None = None,
    reason: str = "order cancelled",
) -> bool:
    if order.payment_id is None:
        order.status = "cancelled_failed"
        order.payment_error = "refund failed: order has no payment_id"
        order.saga = order.saga + ["REFUND failed: order has no payment_id"]
        await session.commit()
        return False

    base_key = idempotency_key or f"order:{order.id}"
    try:
        res = await _publish_and_wait(
            "payment.refund",
            {
                "order_id": order.id,
                "payment_id": str(order.payment_id),
                "idempotency_key": f"{base_key}:refund",
                "reason": reason[:500],
            },
            order.id,
            "refund",
        )
    except asyncio.TimeoutError:
        order.status = "cancelled_failed"
        order.payment_error = "refund timeout: payment service did not respond"
        order.saga = order.saga + [
            f"REFUND timeout: no payment.refunded in {WAIT_TIMEOUT}s "
            "(manual intervention needed)"
        ]
        await session.commit()
        return False

    if res.get("routing_key") != "payment.refunded":
        failure = res.get("failure_reason") or "payment refund failed"
        order.status = "cancelled_failed"
        order.payment_error = f"refund failed: {failure}"[:500]
        order.saga = order.saga + [f"REFUND failed via broker: {failure}"]
        await session.commit()
        return False

    order.payment_status = "refunded"
    order.refund_id = res.get("provider_refund_id")
    order.refunded_at = _parse_dt(res.get("refunded_at"))
    order.saga = order.saga + [f"REFUND ok via broker: {order.refund_id}"]
    await session.commit()
    return True


async def compensate_order(session:AsyncSession, order:Order, idempotency_key: str | None = None):
    try:
        fin = await _publish_and_wait("order.cancelled", payload={
            'order_id': order.id,
            "user_id": order.user_id,
            "tg_chat_id": order.tg_chat_id,
            "reservation_id":order.reservation_id,
            "idempotency_key":idempotency_key
        },
        order_id=order.id,
        stage="final",)
    except asyncio.TimeoutError:
        order.status = "cancelled_failed"
        order.saga = order.saga + [f"4. COMPENSATION sent no stock.cancelled in {WAIT_TIMEOUT}s "
            "(manual intervention needed)"]
        await session.commit()
        raise HTTPException(504, f"compensation timed out")
    if fin.get("routing_key") == "stock.cancelled":
        order.status = "cancelled"
        order.saga = order.saga + [f"4. COMPENSATION ok via broker: reservation {order.reservation_id} "
            "cancelled, stock restored"]
        await session.commit()
        return True
    order.status = "cancelled_failed"
    order.saga = order.saga + [f"4. Compensation failed via broker: {fin}"]
    await session.commit()
    return False

async def _publish_and_wait(routing_key: str, payload: dict, order_id: int, stage: str) -> dict:
    """Регистрирует waiter до публикации, чтобы быстрый ответ не потерялся."""
    fut = _register(order_id, stage)
    try:
        try:
            await asyncio.wait_for(publish(routing_key, payload), timeout=WAIT_TIMEOUT)
        except asyncio.TimeoutError as exc:
            raise asyncio.TimeoutError(f"publish {routing_key} timed out") from exc
        except RuntimeError as exc:
            raise asyncio.TimeoutError(f"publish {routing_key} failed: {exc}") from exc
        return await _wait_for(order_id, stage, WAIT_TIMEOUT, fut=fut)
    finally:
        _discard(order_id, stage, fut)

async def checkout_broker(session:AsyncSession, order:Order, idempotency_key: str | None = None)->Order:
    idem = idempotency_key or f"order:{order.id}"
    try:
        stock = await _publish_and_wait(
            "order.created",
            {"order_id":order.id, "items": [{"product_id":it.product_id, "qty":it.qty} for it in order.items],
             "idempotency_key": idem},
            order.id,
            "stock",
        )
    except asyncio.TimeoutError:
        order.status = "failed"
        order.saga = order.saga + [f"2. RESERVE timeout: no stock.* event in {WAIT_TIMEOUT}s (Inventory down?)"]
        await session.commit()
        raise HTTPException(504, f"reserve timeout: catalog did not respond via broker")
    if stock["routing_key"] == "stock.rejected":
        order.status = "failed"
        order.saga = order.saga + [f"2. RESERVE failed via broker -> abort: {stock.get('reason')}"]
        await session.commit()
        raise HTTPException(status_code=409, detail={"error": "reserve failed", "catalog_detail": stock.get("reason"), "order": order.id})
    if stock["routing_key"] == "stock.reserved":
        stock_by_product = {
            item["product_id"]: item
            for item in stock.get("order_items", [])
        }

        if set(stock_by_product) != {item.product_id for item in order.items}:
            order.status = "failed"
            order.saga = order.saga + ["2. RESERVE: product set mismatch"]
            await session.commit()
            raise HTTPException(502, "reservation item set mismatch")

        for order_item in order.items:
            item = stock_by_product[order_item.product_id]

            if int(item["qty"]) != order_item.qty:
                order.status = "failed"
                order.saga = order.saga + [
                    f"2. RESERVE: qty mismatch for product {order_item.product_id}"
                ]
                await session.commit()
                raise HTTPException(502, "reservation qty mismatch")

            order_item.name = item["name"]
            order_item.price = Decimal(str(item["price"]))

        order.status = "reserved"
        order.saga = order.saga + [f"2. RESERVE user_id, {order.user_id} ok via broker: reservation {stock.get('reservation_id')}, total={stock.get('total')} (stock.reserved)"]
        order.reservation_id = stock.get("reservation_id")
        order.total = Decimal(str(stock["total"]))
        await session.commit()
    payment_key = f"{idem}:payment"
    try:
        pay = await _publish_and_wait("payment.process", payload={"user_id": order.user_id,
                                                                "tg_chat_id": order.tg_chat_id,
                                                                "order_id": order.id,
                                                                "idempotency_key": payment_key,
                                                                "amount":str(order.total),
                                                                "currency":order.currency,
                                                                "customer":order.customer,
                                                                "description":f"Order #{order.id}",
                                                                "metadata":{"reservation_id":order.reservation_id}}, order_id=order.id, stage="payment")
    except asyncio.TimeoutError:
        order.status = "payment_unknown"
        order.payment_status = "pending"
        order.saga = order.saga + [f"3. PAYMENT timeout: no payment.* event in {WAIT_TIMEOUT}s "
            "(reconcile manually)"]
        await session.commit()
        raise  HTTPException(status_code=504, detail="payment timeout: no payment.* event in ")
    routing_key = pay.get("routing_key")
    if routing_key == "payment.failed":
        reason = pay.get("failure_reason")
        order.status = "compensating"
        order.payment_status = "failed"
        order.payment_error = reason
        order.payment_id = (uuid.UUID(pay["payment_id"]) if pay.get("payment_id") else None)
        order.payment_provider = pay.get("payment_provider") or "sandbox"
        order.provider_payment_id = pay.get("provider_payment_id") or None
        order.saga = order.saga + [f"3. PAYMENT FAILED: {reason} -> publish order.cancled"]
        await session.commit()
        await compensate_order(session, order, idem)
        raise HTTPException(402, detail={"error": "payment failed","reason": reason, "order_id":order.id})
    #Успешная оплата
    order.payment_id = (uuid.UUID(pay["payment_id"]) if pay.get("payment_id") else None)
    order.provider_payment_id = pay.get("provider_payment_id")
    order.payment_provider = pay.get("payment_provider") or "sandbox"
    order.payment_status = "succeeded"
    order.payment_error = None
    order.paid_at = (datetime.fromisoformat(pay["paid_at"]) if pay.get("paid_at") else datetime.now(timezone.utc))
    order.status = "paid"
    order.saga = order.saga + [f"3. PAYMENT Ok: {order.provider_payment_id}, total{order.total} -> publish order.confirmed"]
    await session.commit()
    try:
        fin_res = await _publish_and_wait(
            "order.confirmed",
            {"order_id": order.id, "reservation_id": order.reservation_id,
             "idempotency_key": idem},
            order.id,
            "final",
        )
    except asyncio.TimeoutError:
        order.status = "failed"
        order.saga = order.saga + [f"4. CONFIRM timeout: no stock.confirmed in {WAIT_TIMEOUT}s (manual intervention needed)"]
        await session.commit()
        raise HTTPException(504, "confirm timeout: catalog did not respond via broker")
    confirm_key = fin_res.get("routing_key")

    if confirm_key == "stock.confirm_failed":
        reason = fin_res.get("reason") or "stock confirm failed"
        order.status = "compensating"
        order.payment_error = f"confirm failed: {reason}"[:500]
        order.saga = order.saga + [
            f"4. CONFIRM failed via broker: {reason} "
            "-> auto compensation via payment.refund"
        ]
        await session.commit()

        refunded = await refund_via_broker(
            session, order, idem, reason=f"stock confirm failed: {reason}"
        )
        if not refunded:
            raise HTTPException(502, detail={
                "error": "order confirm failed; refund failed",
                "order_id": order.id,
                "order_status": order.status,
                "payment_status": order.payment_status,
                "payment_error": order.payment_error,
            })

        released = await compensate_order(session, order, idem)
        if not released:
            raise HTTPException(502, detail={
                "error": "refund done, reservation not released",
                "order_id": order.id,
                "order_status": order.status,
                "payment_status": order.payment_status,
            })

        raise HTTPException(502, detail={
            "error": "order confirm failed; payment refunded, reservation released/returned",
            "order_id": order.id,
            "order_status": order.status,
            "payment_status": order.payment_status,
            "reason": reason,
        })

    if confirm_key != "stock.confirmed":
        order.status = "failed"
        order.saga = order.saga + [
            f"4. CONFIRM unexpected event: {fin_res} "
            "(manual intervention needed)"
        ]
        await session.commit()
        raise HTTPException(502, detail={
            "error": "unexpected confirm event",
            "order_id": order.id,
        })

    order.status = "completed"
    order.saga = order.saga + [f"4. CONFIRM ok via broker: reservation {order.reservation_id} confirmed -> order CONFIRMED (stock.confirmed)"]
    await session.commit()
    await publish(routing_key="order.completed", payload={"order_id": order.id, "user_id":order.user_id, "tg_chat_id":order.tg_chat_id})
    return OrderOut.model_validate(order)
