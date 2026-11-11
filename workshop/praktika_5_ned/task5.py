import asyncio
import json

import aio_pika
from sqlalchemy import String, Text, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

DB_URL = "postgresql+asyncpg://app:app@localhost:5432/shop"
RABBITMQ_URL = "amqp://guest:guest@localhost:5672//"
QUEUE = "orders"
BATCH_SIZE = 10
POLL_INTERVAL = 0.5


class Base(DeclarativeBase):
    pass


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer: Mapped[str] = mapped_column(String(100))


class Outbox(Base):
    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(100))
    payload: Mapped[str] = mapped_column(Text)
    sent: Mapped[bool] = mapped_column(default=False)


async def create_order(session, customer):
    order = Order(customer=customer)
    session.add(order)
    await session.flush()

    payload = json.dumps(
        {"type": "order.created", "order_id": order.id, "customer": customer},
        ensure_ascii=False,
    )
    session.add(Outbox(event_type="order.created", payload=payload))
    await session.commit()
    return order.id


async def relay_worker(session_factory, channel, queue, stop):
    waiting_shown = False

    while not stop.is_set():
        async with session_factory() as session:
            result = await session.execute(
                select(Outbox)
                .where(Outbox.sent.is_(False))
                .order_by(Outbox.id)
                .limit(BATCH_SIZE)
                .with_for_update(skip_locked=True)
            )
            rows = result.scalars().all()

            if not rows:
                if not waiting_shown:
                    print("воркер: новых событий нет, жду")
                    waiting_shown = True
                await asyncio.sleep(POLL_INTERVAL)
                continue

            waiting_shown = False

            for row in rows:
                await channel.default_exchange.publish(
                    aio_pika.Message(body=row.payload.encode()),
                    routing_key=queue.name,
                )
                row.sent = True

            await session.commit()

        print(f"воркер: забрал {len(rows)} событий, отправил {len(rows)}")


async def main():
    engine = create_async_engine(DB_URL)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    async with connection:
        channel = await connection.channel()
        queue = await channel.declare_queue(QUEUE, durable=True)
        await queue.purge()

        stop = asyncio.Event()
        worker = asyncio.create_task(
            relay_worker(session_factory, channel, queue, stop)
        )
        print("воркер запущен")

        await asyncio.sleep(1)

        for i in range(25):
            async with session_factory() as session:
                await create_order(session, f"клиент {i + 1}")
        print("создано 25 заказов")

        await asyncio.sleep(2.5)
        stop.set()
        await worker

        print("воркер остановлен")

        async with connection.channel() as count_channel:
            info = await count_channel.declare_queue(
                QUEUE, durable=True, passive=True
            )
            print("в очереди RabbitMQ:", info.declaration_result.message_count)

    async with session_factory() as session:
        sent = await session.scalar(
            select(func.count()).select_from(Outbox).where(Outbox.sent.is_(True))
        )
        waiting = await session.scalar(
            select(func.count()).select_from(Outbox).where(Outbox.sent.is_(False))
        )
        print(f"в outbox: отправлено {sent}, ждут {waiting}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
