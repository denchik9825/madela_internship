from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orders import Order
from app.saga.main import compensate_order, refund_via_broker

# отменять можно только заказ, по которому сага уже завершилась
CANCELLABLE = {"completed", "cancelled_failed"}


def _is_cancellable(order: Order) -> bool:
    if order.status in CANCELLABLE:
        return True
    # confirm упал уже после успешной оплаты: деньги списаны, товар зарезервирован
    return order.status == "failed" and order.payment_status == "succeeded"


async def cancel_order(
    session: AsyncSession, order: Order, idempotency_key: str | None = None
) -> Order:
    idem = idempotency_key or f"order:{order.id}:cancel"

    if order.status == "cancelled":
        return order

    if not _is_cancellable(order):
        raise HTTPException(409, f"Нельзя отменить заказ в статусе {order.status!r}")

    if order.payment_status in ("pending", "unknown", "payment_unknown"):
        raise HTTPException(409, "Статус платежа неизвестен, отмена требует ручной проверки")

    order.status = "compensating"
    order.saga = order.saga + ["5. CANCEL: started"]
    # Коммитим до ожидания брокера: не держим FOR UPDATE на строке заказа.
    await session.commit()

    # 1. Возврат денег — через брокер, только если платёж реально прошёл.
    if order.payment_status == "succeeded":
        refunded = await refund_via_broker(
            session, order, idem, reason=f"order {order.id} cancelled by user"
        )
        if not refunded:
            raise HTTPException(502, detail={
                "error": "refund failed",
                "order_id": order.id,
                "payment_error": order.payment_error,
            })

    # 2. Снимаем резерв (или возвращаем списанный товар) через брокер.
    if order.reservation_id is None:
        order.status = "cancelled"
        order.saga = order.saga + ["5. CANCEL: reservation not found, nothing to release"]
        await session.commit()
        return order

    released = await compensate_order(session, order, idem)
    if not released:
        raise HTTPException(502, detail={
            "error": "refund done, reservation not released",
            "order_id": order.id,
        })
    return order
