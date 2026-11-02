import json

import aio_pika

from app.broker import state


async def publish(routing_key: str, payload: dict) -> None:
    if state.broker_exchange is None:
        raise RuntimeError("broker exchange is not initialized")
    body = json.dumps(payload, default=str, ensure_ascii=False).encode()
    await state.broker_exchange.publish(
        aio_pika.Message(
            body=body,
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        ),
        routing_key=routing_key,
    )
