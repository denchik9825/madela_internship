import asyncio
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from task1 import Base, Order, User

DB_URL = "postgresql+asyncpg://app:app@localhost:5432/shop"
ALEMBIC_INI = Path(__file__).resolve().with_name("alembic.ini")

USERS = [
    ("anna@example.com", "Анна Смирнова", 3),
    ("boris@example.com", "Борис Иванов", 1),
    ("vera@example.com", "Вера Кузнецова", 2),
    ("grigory@example.com", "Григорий Орлов", 0),
]


def alembic_config():
    return Config(str(ALEMBIC_INI))


async def prepare():
    engine = create_async_engine(DB_URL)

    async with engine.begin() as conn:
        await conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        users = [
            User(
                email=email,
                full_name=full_name,
                password_hash="hash",
                phone="+79001111111",
            )
            for email, full_name, _ in USERS
        ]
        session.add_all(users)
        await session.flush()

        for user, (_, _, orders_count) in zip(users, USERS):
            for _ in range(orders_count):
                session.add(
                    Order(
                        user_id=user.id,
                        status="paid",
                        total=Decimal("1000.00"),
                    )
                )

        await session.commit()

    await engine.dispose()


async def show_state(title):
    print(f"\n{title}")

    engine = create_async_engine(DB_URL)

    async with engine.connect() as conn:
        columns = (
            await conn.execute(
                text(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_name = 'users'
                    ORDER BY ordinal_position
                    """
                )
            )
        ).scalars().all()

        print("колонки users:", ", ".join(columns))

        if "rating" in columns:
            rows = (
                await conn.execute(
                    text("SELECT full_name, rating FROM users ORDER BY id")
                )
            ).all()
            for full_name, rating in rows:
                print(f"  {full_name}: {rating}")
        else:
            rows = (
                await conn.execute(text("SELECT full_name FROM users ORDER BY id"))
            ).all()
            for (full_name,) in rows:
                print(f"  {full_name}")

    await engine.dispose()


def main():
    asyncio.run(prepare())
    asyncio.run(show_state("до миграции"))

    command.upgrade(alembic_config(), "head")
    asyncio.run(show_state("после upgrade"))

    command.downgrade(alembic_config(), "-1")
    asyncio.run(show_state("после downgrade"))


if __name__ == "__main__":
    main()
