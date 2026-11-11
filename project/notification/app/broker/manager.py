import logging
from functools import partial

from app.broker import state
from app.broker.connection import RobustConnection
from app.broker.handlers import on_notifications_events
from aiogram import Bot
log = logging.getLogger(__name__)

async def broker_start(bot:Bot):
    conn= RobustConnection()
    try:
        state.broker_conn = await conn.robust_connection()
        state.broker_channel = await state.broker_conn.channel()
        await state.broker_channel.set_qos(prefetch_count=20)
        state.broker_exchange = await conn.declare_exchange(state.broker_channel)
        queue = await state.broker_channel.declare_queue("notifications.orders-events", durable=True)
        await queue.bind(state.broker_exchange, "order.cancelled")
        await queue.bind(state.broker_exchange, "order.completed")
        await queue.bind(state.broker_exchange, "payment.succeeded")
        await queue.bind(state.broker_exchange, "payment.failed")
        await queue.consume(partial(on_notifications_events, bot = bot))
        state.broker_ready = True
        log.info("Broker ready")
    except Exception:
        state.broker_ready = False
        log.exception("Broker not ready")
        raise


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