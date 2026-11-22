import logging

from app.broker import state
from app.broker.connection import RabbitMQConn
from app.broker.handlers import on_stock_event   # ← в orders; в catalog — on_order_event

log = logging.getLogger("broker.manager")


async def broker_start() -> None:
    conn = RabbitMQConn()
    try:
        state.broker_conn = await conn.robust_connection()
        state.broker_channel = await state.broker_conn.channel()
        await state.broker_channel.set_qos(prefetch_count=20)
        state.broker_exchange = await conn.declare_exchange(state.broker_channel)

        queue = await state.broker_channel.declare_queue(
            "orders.stock-events", durable=True
        )
        await queue.bind(state.broker_exchange, routing_key="stock.*")
        await queue.bind(state.broker_exchange, routing_key="payment.succeeded")
        await queue.bind(state.broker_exchange, routing_key="payment.failed")
        await queue.bind(state.broker_exchange, routing_key="payment.refunded")
        await queue.bind(state.broker_exchange, routing_key="payment.refund_failed")
        await queue.consume(on_stock_event)

        state.broker_ready = True
        log.info("Broker ready")
    except Exception:
        state.broker_ready = False
        log.exception("Broker not ready")

def broker_is_ready() -> bool:
    conn = state.broker_conn
    channel = state.broker_channel
    if not state.broker_ready or conn is None or channel is None:
        return False
    connected = getattr(conn, "connected", None)
    return (not conn.is_closed
            and connected is not None
            and connected.is_set()
            and  not channel.is_closed
            and channel.is_initialized
            and state.broker_exchange is not None)

async def broker_stop() -> None:
    state.broker_ready = False
    try:
        if state.broker_conn:
            await state.broker_conn.close()
    except Exception:
        log.exception("Error closing RabbitMQ")
    finally:
        state.broker_conn = None
        state.broker_channel = None
        state.broker_exchange = None