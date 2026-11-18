import asyncio
import re

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from task1 import Base

DB_URL = "postgresql+asyncpg://app:app@localhost:5432/shop"

USERS_COUNT = 20000
PRODUCTS_COUNT = 500
ORDERS_COUNT = 500000

SLOW_QUERY = """
SELECT o.id, o.user_id, o.total, o.created_at
FROM orders o
WHERE o.status = 'paid'
  AND o.created_at >= timestamp '2026-12-01'
ORDER BY o.created_at DESC
LIMIT 50
"""

SEED_SQL = [
    f"""
    INSERT INTO users (email, full_name, password_hash, phone, created_at)
    SELECT 'user' || i || '@example.com',
           'Покупатель ' || i,
           'hash',
           '+7900' || lpad(i::text, 7, '0'),
           timestamp '2026-01-01' + random() * interval '364 days'
    FROM generate_series(1, {USERS_COUNT}) AS s(i)
    """,
    f"""
    INSERT INTO products (title, description, price, stock, is_active, created_at)
    SELECT 'Товар ' || i,
           'Описание товара ' || i,
           round((random() * 40000 + 500)::numeric, 2),
           (random() * 100)::int,
           true,
           timestamp '2026-01-01'
    FROM generate_series(1, {PRODUCTS_COUNT}) AS s(i)
    """,
    f"""
    WITH data AS (
        SELECT (random() * {USERS_COUNT - 1})::int + 1 AS user_id,
               (ARRAY['new', 'paid', 'shipped', 'delivered', 'cancelled'])
                   [floor(random() * 5)::int + 1] AS status,
               round((random() * 50000 + 500)::numeric, 2) AS total,
               timestamp '2026-01-01' + random() * interval '364 days' AS created_at
        FROM generate_series(1, {ORDERS_COUNT})
    )
    INSERT INTO orders (user_id, status, total, created_at, updated_at)
    SELECT user_id, status, total, created_at, created_at
    FROM data
    """,
    f"""
    INSERT INTO order_items (order_id, product_id, product_title, quantity, unit_price)
    SELECT o.id, p.id, p.title, (o.id % 3) + 1, p.price
    FROM orders o
    JOIN products p ON p.id = (o.id % {PRODUCTS_COUNT}) + 1
    """,
    f"""
    INSERT INTO order_items (order_id, product_id, product_title, quantity, unit_price)
    SELECT o.id, p.id, p.title, (o.id % 2) + 1, p.price
    FROM orders o
    JOIN products p ON p.id = ((o.id + 37) % {PRODUCTS_COUNT}) + 1
    """,
    "ANALYZE",
]

INDEX_SQL = """
CREATE INDEX idx_orders_status_created
ON orders (status, created_at DESC)
"""


async def seed(session):
    for sql in SEED_SQL:
        await session.execute(text(sql))
    await session.commit()


async def explain(session, sql):
    result = await session.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {sql}"))
    return "\n".join(row[0] for row in result)


def execution_time(plan):
    match = re.search(r"Execution Time: ([\d.]+) ms", plan)
    if not match:
        return 0.0
    return float(match.group(1))


async def main():
    engine = create_async_engine(DB_URL)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        await seed(session)
        print(f"загружено: {USERS_COUNT} пользователей, {ORDERS_COUNT} заказов")

        before = await explain(session, SLOW_QUERY)
        before_time = execution_time(before)

        print("\nплан до индекса:")
        print(before)

        await session.execute(text(INDEX_SQL))
        await session.execute(text("ANALYZE orders"))
        await session.commit()

        after = await explain(session, SLOW_QUERY)
        after_time = execution_time(after)

        print("\nплан после индекса:")
        print(after)

        print(f"\nвремя до индекса: {before_time:.2f} мс")
        print(f"время после индекса: {after_time:.2f} мс")

        if after_time > 0:
            print(f"ускорение: {before_time / after_time:.1f} раз")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
