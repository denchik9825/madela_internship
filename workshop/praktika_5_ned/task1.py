import asyncio

import aio_pika

URL = "amqp://guest:guest@localhost/"
QUEUE = "hello"


async def main():
    connection = await aio_pika.connect_robust(URL)

    async with connection:
        channel = await connection.channel()
        queue = await channel.declare_queue(QUEUE, durable=True)

        text = "Привет, RabbitMQ!"
        await channel.default_exchange.publish(
            aio_pika.Message(body=text.encode()),
            routing_key=QUEUE,
        )
        print("Отправлено:", text)

        message = await queue.get(timeout=5)
        if message is None:
            print("Сообщение не пришло")
            return

        print("Получено:", message.body.decode())
        await message.ack()


if __name__ == "__main__":
    asyncio.run(main())
