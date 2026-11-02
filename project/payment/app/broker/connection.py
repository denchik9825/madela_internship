import asyncio
import logging
import os

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractExchange, AbstractRobustConnection

log = logging.getLogger("payment.broker.connection")


class RabbitMQConn:
    async def robust_connection(
        self, retries: int = 30, delay: int = 2
    ) -> AbstractRobustConnection:
        url = os.getenv("RABBITMQ_URL")
        if not url:
            raise EnvironmentError("RABBITMQ_URL not set")

        last: Exception | None = None
        for retry in range(1, max(1, retries) + 1):
            try:
                conn = await aio_pika.connect_robust(url=url)
                log.info("Connected to RabbitMQ on attempt %s", retry)
                return conn
            except Exception as exc:
                last = exc
                log.warning("RabbitMQ connect attempt %s failed: %s", retry, exc)
                await asyncio.sleep(delay)
        raise RuntimeError(f"RabbitMQ connection failed: {last}")

    async def declare_exchange(self, channel: AbstractChannel) -> AbstractExchange:
        name = os.getenv("EXCHANGE_NAME", "shop")
        return await channel.declare_exchange(
            name, aio_pika.ExchangeType.TOPIC, durable=True
        )
