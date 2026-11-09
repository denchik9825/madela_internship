import json

import aio_pika
from aio_pika import Message

from app.broker import state

async def publish(routing_key:str, payload:dict):
    if state.broker_exchange is None:
        raise RuntimeError("broker exchange is not initialized")
    body = json.dumps(payload, default=str).encode()
    await state.broker_exchange.publish(
        Message(body=body,
                content_type="application/json",
                delivery_mode=2),
        routing_key = routing_key,
    )
