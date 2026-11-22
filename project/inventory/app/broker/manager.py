import logging

from app.broker import state
from app.broker.connection import RabbitMQConnection
from app.broker.handlers import on_inventory_event

log = logging.getLogger("inventory_broker.manager")

async def broker_start():
    conn = RabbitMQConnection()
    try:
        state.broker_conn = await conn.robust_connection()
        state.broker_channel = await state.broker_conn.channel()
        await state.broker_channel.set_qos(prefetch_count=20)
        state.broker_exchange = await conn.declare_exchange(state.broker_channel)
        queue = await state.broker_channel.declare_queue("inventory.stock-events", durable=True)
        try:
            await queue.unbind(exchange=state.broker_exchange, routing_key="order.*")
        except Exception:
            log.exception("Could not unbind order.* from inventory queue")
        for routing_key in ("order.created", "order.cancelled", "order.confirmed"):
            await queue.bind(exchange=state.broker_exchange, routing_key=routing_key)
        await queue.bind(exchange=state.broker_exchange, routing_key="catalog.*")
        await queue.consume(on_inventory_event)
        state.broker_ready = True
        log.info("Inventory broker started.")
    except Exception as e:
        state.broker_ready = False
        log.error(e)

async def broker_stop():
    state.broker_ready = False
    log.info("Inventory broker stopped.")
    try:
        if state.broker_conn:
            await state.broker_conn.close()
    except Exception:
        log.exception("Error closing RabbitMQ")
    finally:
        state.broker_conn = None
        state.broker_channel = None
        state.broker_exchange = None