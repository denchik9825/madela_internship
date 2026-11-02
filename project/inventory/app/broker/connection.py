import asyncio
import logging
import os

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractRobustConnection, AbstractExchange

log = logging.getLogger('broker_inventory')

class RabbitMQConnection:
    async def robust_connection(
        self, retries: int = 30, delay: int = 2
    ) -> AbstractRobustConnection:
        RABBITMQ_URL = os.getenv("RABBITMQ_URL")

        if not RABBITMQ_URL:
            raise EnvironmentError("RABBITMQ_URL not set")
        last: Exception | None = None
        for retry in range(1, max(1, retries) + 1):
            try:
                conn = await aio_pika.connect_robust(url=RABBITMQ_URL)
                log.info("Connected to RabbitMQ on attempt %s", retry)
                return conn
            except Exception as e:
                last = e
                log.warning("RabbitMQ connect attempt %s failed: %s", retry, e)
                await asyncio.sleep(delay)
        raise RuntimeError(f"RabbitMQ connection failed: {last}")

    async def declare_exchange(self, channel: AbstractChannel) -> AbstractExchange:
        EXCHANGE_NAME = os.getenv("EXCHANGE_NAME")
        return await channel.declare_exchange(
            EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True
        )