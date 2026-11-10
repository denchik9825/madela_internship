import asyncio
import logging
import os

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractRobustConnection, AbstractExchange

log = logging.getLogger(__name__)

class RobustConnection:
    async def robust_connection(self, retries:int=30, delay:int=2)-> AbstractRobustConnection:
        RABBITMQ_URL = os.environ.get("RABBITMQ_URL")
        if not RABBITMQ_URL:
            raise EnvironmentError("RABBITMQ_URL not set")
        last: Exception|None = None
        for retry in range(1, retries+1):
            try:
                conn = await aio_pika.connect_robust(RABBITMQ_URL)
                log.info("Connected to RabbitMQ on attempt %s", retry)
                return conn
            except Exception as e:
                last = e
                log.warning("Connection to RabbitMQ on attempt %s failed: %s", retry, e )
                await asyncio.sleep(delay)
        raise RuntimeError(f"RabbitMQ connection failed: {last}")

    async def declare_exchange(self, channel:AbstractChannel)->AbstractExchange:
        EXCHANGE_NAME = os.environ.get("EXCHANGE_NAME")
        return await channel.declare_exchange(EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True)
