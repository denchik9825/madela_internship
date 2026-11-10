import asyncio
import json
import logging

from app.broker.publisher import publish
from app.database.main import async_session
from app.exceptions import CannotCancel, CannotConfirm, InsufficientStock, ProductNotFound
from app.idempotency import abort, begin, finish
from app.services.service import (
    add_inventory_product,
    get_reservation_by_order_id,
    reservation_cancel,
    reservation_confirmed,
    reservation_order,
    update_inventory_product,
)

log = logging.getLogger('inventory_broker.handlers')

# routing_key брокера -> пространство имён ключа в Redis
IDEM_KINDS = {
    "order.created": "reserve",
    "order.cancelled": "cancel",
    "order.confirmed": "confirm",
}


async def on_inventory_event(message):
    async with message.process(requeue=True):
        rk = message.routing_key or ""
        try:
            body = json.loads(message.body.decode())
        except json.decoder.JSONDecodeError:
            log.warning("Плохое тело запроса по rk: %s", rk)
            return

        kind = IDEM_KINDS.get(rk)
        idem_key = body.get("idempotency_key")

        if kind:
            state, cached = await begin(kind, idem_key)

            if state == "replay":
                # уже выполняли — публикуем сохранённый ответ, БД не трогаем
                if cached and cached.get("routing_key"):
                    await publish(
                        routing_key=cached["routing_key"],
                        payload=cached.get("payload") or {},
                    )
                return

            if state == "busy":
                # дубль пришёл, пока первый ещё работает — ответит первый
                log.warning("Дубль %s по ключу %s ещё выполняется", rk, idem_key)
                return

        finished = False

        async def emit(routing_key: str, payload: dict) -> None:
            nonlocal finished
            await publish(routing_key=routing_key, payload=payload)
            if kind:
                await finish(
                    kind,
                    idem_key,
                    {"routing_key": routing_key, "payload": payload},
                )
            finished = True

        try:
            async with async_session() as session:
                if rk == "catalog.created":
                    res = await add_inventory_product(body, session)
                    await session.commit()
                    await publish(routing_key="inventory.created", payload=res)

                elif rk == "catalog.updated":
                    res=  await update_inventory_product(body, session)
                    await session.commit()
                    await publish(routing_key="inventory.updated", payload=res)
                elif rk == "order.created":
                    order_id = body.get("order_id")
                    if order_id is None:
                        log.warning("order.created without order_id, body=%r", body)
                        if kind:
                            await abort(kind, idem_key)
                        return

                    existing = await get_reservation_by_order_id(order_id, session)
                    if existing and existing.status == "reserved":
                        await emit(routing_key="stock.reserved",
                                      payload={"reservation_id": existing.id, "order_id": existing.order_id,
                                               "total": str(existing.total),
                                               "order_items":[
                                                   {"product_id": item.product_id, "name": item.name, "price": str(item.price),
                                                    "qty": item.qty} for item in existing.order_items]})
                        return

                    if existing and existing.status in ("released", "committed"):
                        log.warning(
                            "order.created: заказ %s уже имеет резерв %s в статусе %s",
                            order_id, existing.id, existing.status,
                        )
                        await emit("stock.rejected", payload={
                            "order_id": order_id,
                            "reason": f"reservation already {existing.status}",
                        })
                        return

                    try:
                        res, stock_changes = await reservation_order(body, session)
                    except (InsufficientStock, ProductNotFound) as e:
                        await emit("stock.rejected", payload={"order_id": order_id, "reason": str(e)})
                        return
                    await session.commit()
                    await publish("inventory.changes_stock", stock_changes)
                    await emit(routing_key="stock.reserved", payload=res)
                elif rk == "order.cancelled":
                    order_id = body.get("order_id")
                    existing = await get_reservation_by_order_id(order_id, session)
                    if existing and existing.status == "released":
                        await emit(routing_key="stock.cancelled", payload={"order_id":existing.order_id, "reservation_id": existing.id})
                        return
                    if existing and existing.status == "committed":
                        await emit(
                            routing_key="stock.cancel_failed",
                            payload={"order_id": order_id, "reason": "reservation already committed"},
                        )
                        return

                    try:
                        res, stock_changes = await reservation_cancel(body, session)
                    except (CannotCancel, ProductNotFound) as e:
                        await emit("stock.cancel_failed", payload={"order_id": order_id, "reason": str(e)})
                        return
                    await session.commit()
                    await publish("inventory.changes_stock", stock_changes)
                    await emit(routing_key="stock.cancelled", payload=res)
                elif rk == "order.confirmed":
                    order_id = body.get("order_id")
                    existing = await get_reservation_by_order_id(order_id, session)
                    if existing and existing.status == "committed":
                        await emit(routing_key="stock.confirmed", payload={"order_id": order_id, "reservation_id": existing.id})
                        return
                    if existing and existing.status == "released":
                        await emit(
                            routing_key="stock.confirm_failed",
                            payload={"order_id": order_id, "reason": "reservation already released"},
                        )
                        return

                    try:
                        res = await reservation_confirmed(body, session)
                    except CannotConfirm as e:
                        await emit(
                            routing_key="stock.confirm_failed",
                            payload={"order_id": order_id, "reason": str(e)},
                        )
                        return
                    await session.commit()
                    await emit(routing_key="stock.confirmed", payload=res)
                else:
                    log.warning("Unknown routing key: %s", rk)

        except Exception:
            if kind and not finished:
                await abort(kind, idem_key)
            raise
