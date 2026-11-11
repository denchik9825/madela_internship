import asyncio
import time

import aio_pika

URL = "amqp://guest:guest@localhost:5672//"
MAIN_QUEUE = "tasks.main"
DLQ = "tasks.dlq"
DLX = "tasks.dlx"
RETRY_DELAYS = [1, 2, 4]
MAX_ATTEMPTS = 3


async def declare(channel):
    dlx = await channel.declare_exchange(
        DLX, aio_pika.ExchangeType.DIRECT, durable=True
    )
    dlq = await channel.declare_queue(DLQ, durable=True)
    await dlq.bind(dlx, routing_key=DLQ)

    main = await channel.declare_queue(
        MAIN_QUEUE,
        durable=True,
        arguments={
            "x-dead-letter-exchange": DLX,
            "x-dead-letter-routing-key": DLQ,
        },
    )

    retry_queues = []
    for delay in RETRY_DELAYS:
        queue = await channel.declare_queue(
            f"{MAIN_QUEUE}.retry.{delay}",
            durable=True,
            arguments={
                "x-message-ttl": delay * 1000,
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": MAIN_QUEUE,
            },
        )
        retry_queues.append(queue)

    return main, dlq, dlx, retry_queues


async def handle(message, channel, dlx):
    attempt = (message.headers or {}).get("attempt", 1)
    print(f"попытка {attempt}: {message.body.decode()}")

    if attempt < MAX_ATTEMPTS:
        delay = RETRY_DELAYS[attempt - 1]
        await channel.default_exchange.publish(
            aio_pika.Message(
                body=message.body,
                headers={"attempt": attempt + 1},
            ),
            routing_key=f"{MAIN_QUEUE}.retry.{delay}",
        )
        print(f"ошибка, повтор через {delay} сек")
    else:
        await dlx.publish(
            aio_pika.Message(
                body=message.body,
                headers={"attempt": attempt},
            ),
            routing_key=DLQ,
        )
        print("попытки кончились, сообщение ушло в DLQ")

    await message.ack()


async def main():
    connection = await aio_pika.connect_robust(URL)

    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)

        main_queue, dlq, dlx, retry_queues = await declare(channel)

        await main_queue.purge()
        await dlq.purge()
        for queue in retry_queues:
            await queue.purge()

        await channel.default_exchange.publish(
            aio_pika.Message(
                body=b'{"order_id": 1}',
                headers={"attempt": 1},
            ),
            routing_key=MAIN_QUEUE,
        )
        print("отправили заказ 1")

        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            try:
                message = await main_queue.get(timeout=1)
            except aio_pika.exceptions.QueueEmpty:
                continue
            await handle(message, channel, dlx)

        async with connection.channel() as count_channel:
            info = await count_channel.declare_queue(
                DLQ, durable=True, passive=True
            )
            print("в DLQ сообщений:", info.declaration_result.message_count)

        try:
            message = await dlq.get(timeout=2)
        except aio_pika.exceptions.QueueEmpty:
            message = None

        if message is not None:
            print("достали из DLQ:", message.body.decode(), message.headers)
            await message.ack()


if __name__ == "__main__":
    asyncio.run(main())
