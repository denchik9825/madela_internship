import asyncio
import logging
import json

log = logging.getLogger('broker-handler')
_pending:dict[str, asyncio.Future] = {}

def _key(order_id:int, stage:str):
    return f"{order_id}:{stage}"

def _register(order_id:int, stage:str) -> asyncio.Future:
    """Регистрирует ожидание до публикации, чтобы быстрый ответ не потерялся."""
    loop = asyncio.get_running_loop()
    fut = loop.create_future()
    _pending[_key(order_id, stage)] = fut
    return fut

def _discard(order_id:int, stage:str, fut:asyncio.Future | None = None) -> None:
    key = _key(order_id, stage)
    if fut is None or _pending.get(key) is fut:
        _pending.pop(key, None)

async def _wait_for(order_id:int, stage:str, timeout:int, fut:asyncio.Future | None = None):
    own_waiter = fut is None
    if own_waiter:
        fut = _register(order_id, stage)
    try:
        return await asyncio.wait_for(fut, timeout=timeout)
    finally:
        if own_waiter:
            _discard(order_id, stage, fut)

def _resolve(order_id:int, stage:str, payload:dict):
    fut = _pending.get(_key(order_id, stage), None)
    if fut and not fut.done():
        fut.set_result(payload)
    else:
        logging.warning("no waiter for order %s stage %s (payload dropped)", order_id, stage)

async def on_stock_event(message):
    async with message.process():
        rk = message.routing_key or ""
        try:
            evt = json.loads(message.body.decode())
        except Exception:
            log.warning("Плохое тело запроса по rk: %s", rk)
            return
        order_id = evt.get("order_id")
        log.info(f"Получили по ключу {rk}, такой id заказа {order_id}")
        if rk in ("stock.reserved", "stock.rejected"):
            _resolve(order_id,"stock", {"routing_key":rk, **evt})
        elif rk in ("payment.succeeded", "payment.failed"):
            _resolve(order_id,"payment", {"routing_key":rk, **evt})
        elif rk in ("payment.refunded", "payment.refund_failed"):
            _resolve(order_id, "refund", {"routing_key": rk, **evt})
        elif rk in ("stock.confirmed", "stock.confirm_failed", "stock.cancelled", "stock.cancel_failed"):
            _resolve(order_id,"final", {"routing_key":rk, **evt})
        else:
            log.warning(f"Такого routing_key не существует")
