import logging

from app.broker import state
from app.broker.connection import RabbitMQConn
from app.broker.handlers import on_payment_event, on_refund_event

log = logging.getLogger("payment.broker.manager")

QUEUE_NAME = "payment.process-events"
REFUND_QUEUE_NAME = "payment.refund-events"
BINDING_KEY = "payment.process"
REFUND_BINDING_KEY = "payment.refund"


async def broker_start() -> None:
    conn = RabbitMQConn()
    try:
        state.broker_conn = await conn.robust_connection()
        state.broker_channel = await state.broker_conn.channel()
        await state.broker_channel.set_qos(prefetch_count=10)
        state.broker_exchange = await conn.declare_exchange(state.broker_channel)

        queue = await state.broker_channel.declare_queue(QUEUE_NAME, durable=True)
        # Только команда. Если привязать payment.*, сервис начнёт потреблять
        # собственные события payment.succeeded/failed.
        await queue.bind(state.broker_exchange, routing_key=BINDING_KEY)
        await queue.consume(on_payment_event)

        refund_queue = await state.broker_channel.declare_queue(
            REFUND_QUEUE_NAME, durable=True
        )
        await refund_queue.bind(
            state.broker_exchange, routing_key=REFUND_BINDING_KEY
        )
        await refund_queue.consume(on_refund_event)

        state.broker_ready = True
        log.info(
            "Payment broker ready, queues=%s,%s keys=%s,%s exchange=%s",
            QUEUE_NAME,
            REFUND_QUEUE_NAME,
            BINDING_KEY,
            REFUND_BINDING_KEY,
            state.broker_exchange.name,
        )
    except Exception:
        state.broker_ready = False
        log.exception("Payment broker not ready")


def broker_is_ready() -> bool:
    conn = state.broker_conn
    channel = state.broker_channel
    if not state.broker_ready or conn is None or channel is None:
        return False
    connected = getattr(conn, "connected", None)
    return (
        not conn.is_closed
        and connected is not None
        and connected.is_set()
        and not channel.is_closed
        and channel.is_initialized
        and state.broker_exchange is not None
    )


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
