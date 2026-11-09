import asyncio
import logging

from app.broker.connection import RabbitMQConnection
from app.broker import state
from app.broker.handlers import on_catalog_inventory

log = logging.getLogger(__name__)

async def broker_start():
    conn = RabbitMQConnection()
    try:
        state.broker_conn = await conn.robust_connection()
        state.broker_channel = await state.broker_conn.channel()
        await state.broker_channel.set_qos(prefetch_count=20)
        state.broker_exchange = await conn.declare_exchange(state.broker_channel)
        queue = await state.broker_channel.declare_queue("catalog.stock-events", durable=True)
        await queue.bind(exchange=state.broker_exchange, routing_key="inventory.*")
        await queue.consume(on_catalog_inventory)
        state.broker_ready = True
    except Exception as e:
        state.broker_ready = False
        log.error(e)

async def broker_stop():
    state.broker_ready = False
    log.info("Catalog broker stoped")
    try:
        if state.broker_conn:
         await state.broker_conn.close()
    except Exception:
        log.exception("Error closing RabbitMQ")
    finally:
        state.broker_conn = None
        state.broker_channel = None
        state.broker_exchange = None