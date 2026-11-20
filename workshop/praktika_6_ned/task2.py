import asyncio
from datetime import datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from task1 import Base, Order, OrderItem, Product, User

DB_URL = "postgresql+asyncpg://app:app@localhost:5432/shop"

USERS = [
    ("anna@example.com", "Анна Смирнова", "+79001111111"),
    ("boris@example.com", "Борис Иванов", "+79002222222"),
    ("vera@example.com", "Вера Кузнецова", "+79003333333"),
    ("grigory@example.com", "Григорий Орлов", "+79004444444"),
    ("darya@example.com", "Дарья Лебедева", "+79005555555"),
]

PRODUCTS = [
    ("Клавиатура", Decimal("4500.00"), 10),
    ("Мышь", Decimal("1500.00"), 25),
    ("Монитор", Decimal("25000.00"), 8),
    ("Ноутбук", Decimal("75000.00"), 5),
    ("Наушники", Decimal("8000.00"), 12),
    ("Коврик", Decimal("900.00"), 30),
    ("Веб-камера", Decimal("3000.00"), 6),
]

ORDERS = [
    (0, "paid", datetime(2026, 1, 5, 10, 0), [(0, 1), (1, 2)]),
    (0, "delivered", datetime(2026, 2, 10, 12, 30), [(2, 1)]),
    (0, "shipped", datetime(2026, 3, 15, 9, 15), [(4, 1)]),
    (1, "paid", datetime(2026, 1, 20, 18, 0), [(3, 1)]),
    (1, "cancelled", datetime(2026, 2, 25, 14, 45), [(0, 2)]),
    (2, "delivered", datetime(2026, 1, 8, 11, 20), [(1, 1), (5, 1)]),
    (2, "delivered", datetime(2026, 2, 14, 16, 40), [(2, 1), (4, 1)]),
    (2, "paid", datetime(2026, 3, 1, 10, 5), [(0, 1)]),
    (2, "new", datetime(2026, 3, 20, 20, 10), [(5, 3)]),
    (3, "cancelled", datetime(2026, 2, 5, 13, 25), [(4, 2)]),
]

QUERIES = [
    (
        "1. JOIN: заказы с покупателями",
        """
        SELECT o.id, u.full_name, o.status, o.total
        FROM orders o
        JOIN users u ON u.id = o.user_id
        ORDER BY o.id
        """,
    ),
    (
        "2. LEFT JOIN и агрегация: сколько заказов и на какую сумму у каждого",
        """
        SELECT u.full_name,
               COUNT(o.id) AS orders_count,
               COALESCE(SUM(o.total), 0) AS total_sum
        FROM users u
        LEFT JOIN orders o ON o.user_id = u.id
        GROUP BY u.id, u.full_name
        ORDER BY total_sum DESC
        """,
    ),
    (
        "3. JOIN трёх таблиц: позиции оплаченных заказов",
        """
        SELECT o.id AS order_id, u.full_name, p.title, oi.quantity, oi.unit_price
        FROM orders o
        JOIN users u ON u.id = o.user_id
        JOIN order_items oi ON oi.order_id = o.id
        JOIN products p ON p.id = oi.product_id
        WHERE o.status = 'paid'
        ORDER BY o.id, p.title
        """,
    ),
    (
        "4. GROUP BY: статистика по статусам заказов",
        """
        SELECT status,
               COUNT(*) AS orders_count,
               SUM(total) AS status_total,
               ROUND(AVG(total), 2) AS avg_total
        FROM orders
        GROUP BY status
        ORDER BY orders_count DESC
        """,
    ),
    (
        "5. HAVING: покупатели с выручкой больше 20000 без отменённых заказов",
        """
        SELECT u.full_name, SUM(o.total) AS total_sum
        FROM users u
        JOIN orders o ON o.user_id = u.id
        WHERE o.status <> 'cancelled'
        GROUP BY u.id, u.full_name
        HAVING SUM(o.total) > 20000
        ORDER BY total_sum DESC
        """,
    ),
    (
        "6. MIN, MAX, AVG по всем заказам",
        """
        SELECT COUNT(*) AS total_orders,
               MIN(total) AS min_total,
               MAX(total) AS max_total,
               ROUND(AVG(total), 2) AS avg_total
        FROM orders
        """,
    ),
    (
        "7. Товары, которые ни разу не заказывали",
        """
        SELECT p.id, p.title
        FROM products p
        LEFT JOIN order_items oi ON oi.product_id = p.id
        WHERE oi.id IS NULL
        ORDER BY p.id
        """,
    ),
    (
        "8. Сколько штук каждого товара продали",
        """
        SELECT p.title, COALESCE(SUM(oi.quantity), 0) AS sold
        FROM products p
        LEFT JOIN order_items oi ON oi.product_id = p.id
        GROUP BY p.id, p.title
        ORDER BY sold DESC
        """,
    ),
    (
        "9. Подзапрос в WHERE: заказы дороже среднего",
        """
        SELECT id, user_id, total
        FROM orders
        WHERE total > (SELECT AVG(total) FROM orders)
        ORDER BY total DESC
        """,
    ),
    (
        "10. Скалярный подзапрос в SELECT: отклонение от среднего чека",
        """
        SELECT o.id,
               o.total,
               (SELECT ROUND(AVG(total), 2) FROM orders) AS avg_total,
               ROUND(o.total - (SELECT AVG(total) FROM orders), 2) AS diff
        FROM orders o
        ORDER BY o.id
        """,
    ),
    (
        "11. Коррелированный подзапрос: самый дорогой заказ каждого покупателя",
        """
        SELECT o.id, u.full_name, o.total
        FROM orders o
        JOIN users u ON u.id = o.user_id
        WHERE o.total = (
            SELECT MAX(o2.total)
            FROM orders o2
            WHERE o2.user_id = o.user_id
        )
        ORDER BY o.id
        """,
    ),
    (
        "12. Коррелированный подзапрос: заказы дороже среднего чека своего покупателя",
        """
        SELECT o.id,
               u.full_name,
               o.total,
               (SELECT ROUND(AVG(o2.total), 2)
                FROM orders o2
                WHERE o2.user_id = o.user_id) AS user_avg
        FROM orders o
        JOIN users u ON u.id = o.user_id
        WHERE o.total > (
            SELECT AVG(o2.total)
            FROM orders o2
            WHERE o2.user_id = o.user_id
        )
        ORDER BY o.id
        """,
    ),
    (
        "13. EXISTS: покупатели без единого заказа",
        """
        SELECT u.full_name
        FROM users u
        WHERE NOT EXISTS (
            SELECT 1
            FROM orders o
            WHERE o.user_id = u.id
        )
        ORDER BY u.full_name
        """,
    ),
    (
        "14. CTE: выручка по покупателям",
        """
        WITH user_revenue AS (
            SELECT u.id, u.full_name, SUM(o.total) AS revenue
            FROM users u
            JOIN orders o ON o.user_id = u.id
            WHERE o.status <> 'cancelled'
            GROUP BY u.id, u.full_name
        )
        SELECT full_name, revenue
        FROM user_revenue
        ORDER BY revenue DESC
        """,
    ),
    (
        "15. CTE и LIMIT: топ-3 покупателя по выручке",
        """
        WITH user_revenue AS (
            SELECT u.id, u.full_name, SUM(o.total) AS revenue
            FROM users u
            JOIN orders o ON o.user_id = u.id
            WHERE o.status <> 'cancelled'
            GROUP BY u.id, u.full_name
        )
        SELECT full_name, revenue
        FROM user_revenue
        ORDER BY revenue DESC
        LIMIT 3
        """,
    ),
    (
        "16. CTE: доля каждого статуса в общем числе заказов",
        """
        WITH status_stats AS (
            SELECT status, COUNT(*) AS cnt, SUM(total) AS amount
            FROM orders
            GROUP BY status
        )
        SELECT s.status,
               s.cnt,
               s.amount,
               ROUND(100.0 * s.cnt / (SELECT COUNT(*) FROM orders), 1) AS percent
        FROM status_stats s
        ORDER BY s.cnt DESC
        """,
    ),
    (
        "17. Рекурсивный CTE: число заказов по месяцам",
        """
        WITH RECURSIVE months AS (
            SELECT 1 AS month
            UNION ALL
            SELECT month + 1 FROM months WHERE month < 12
        )
        SELECT m.month, COUNT(o.id) AS orders_count
        FROM months m
        LEFT JOIN orders o ON EXTRACT(MONTH FROM o.created_at) = m.month
        GROUP BY m.month
        ORDER BY m.month
        """,
    ),
    (
        "18. ROW_NUMBER: номер заказа внутри покупателя",
        """
        SELECT u.full_name,
               o.id AS order_id,
               o.created_at::date AS order_date,
               o.total,
               ROW_NUMBER() OVER (
                   PARTITION BY o.user_id
                   ORDER BY o.created_at
               ) AS order_number
        FROM orders o
        JOIN users u ON u.id = o.user_id
        ORDER BY u.full_name, order_number
        """,
    ),
    (
        "19. RANK: место покупателей по выручке",
        """
        WITH user_revenue AS (
            SELECT u.id, u.full_name, SUM(o.total) AS revenue
            FROM users u
            JOIN orders o ON o.user_id = u.id
            WHERE o.status <> 'cancelled'
            GROUP BY u.id, u.full_name
        )
        SELECT full_name, revenue,
               RANK() OVER (ORDER BY revenue DESC) AS place
        FROM user_revenue
        ORDER BY place
        """,
    ),
    (
        "20. Накопительная сумма по датам заказов",
        """
        SELECT id,
               created_at::date AS order_date,
               total,
               SUM(total) OVER (ORDER BY created_at, id) AS running_total
        FROM orders
        ORDER BY created_at, id
        """,
    ),
    (
        "21. LAG: сколько дней прошло с предыдущего заказа покупателя",
        """
        SELECT u.full_name,
               o.created_at::date AS order_date,
               LAG(o.created_at::date) OVER (
                   PARTITION BY o.user_id
                   ORDER BY o.created_at
               ) AS previous_date,
               o.created_at::date - LAG(o.created_at::date) OVER (
                   PARTITION BY o.user_id
                   ORDER BY o.created_at
               ) AS days_diff
        FROM orders o
        JOIN users u ON u.id = o.user_id
        ORDER BY u.full_name, order_date
        """,
    ),
    (
        "22. AVG OVER PARTITION BY: отклонение заказа от среднего по статусу",
        """
        SELECT id,
               status,
               total,
               ROUND(AVG(total) OVER (PARTITION BY status), 2) AS avg_by_status,
               ROUND(total - AVG(total) OVER (PARTITION BY status), 2) AS diff
        FROM orders
        ORDER BY status, id
        """,
    ),
    (
        "23. NTILE: разбить заказы на три группы по сумме",
        """
        SELECT id, total, NTILE(3) OVER (ORDER BY total DESC) AS bucket
        FROM orders
        ORDER BY total DESC
        """,
    ),
    (
        "24. FILTER: доставленные и отменённые заказы по покупателям",
        """
        SELECT u.full_name,
               COUNT(*) FILTER (WHERE o.status = 'delivered') AS delivered,
               COUNT(*) FILTER (WHERE o.status = 'cancelled') AS cancelled,
               COALESCE(SUM(o.total) FILTER (WHERE o.status <> 'cancelled'), 0) AS revenue
        FROM users u
        JOIN orders o ON o.user_id = u.id
        GROUP BY u.id, u.full_name
        ORDER BY u.full_name
        """,
    ),
    (
        "25. DISTINCT ON: последний заказ каждого покупателя",
        """
        SELECT DISTINCT ON (o.user_id)
               u.full_name,
               o.id AS last_order_id,
               o.created_at::date AS order_date,
               o.total
        FROM orders o
        JOIN users u ON u.id = o.user_id
        ORDER BY o.user_id, o.created_at DESC
        """,
    ),
    (
        "26. ROLLUP: суммы по статусам и общий итог",
        """
        SELECT status,
               COUNT(*) AS orders_count,
               SUM(total) AS total_sum
        FROM orders
        GROUP BY ROLLUP (status)
        ORDER BY status NULLS LAST
        """,
    ),
]


async def seed(session):
    users = [
        User(email=email, full_name=name, password_hash="hash", phone=phone)
        for email, name, phone in USERS
    ]
    products = [
        Product(title=title, price=price, stock=stock)
        for title, price, stock in PRODUCTS
    ]
    session.add_all(users + products)
    await session.flush()

    for user_idx, status, created_at, items in ORDERS:
        order = Order(
            user_id=users[user_idx].id,
            status=status,
            created_at=created_at,
            updated_at=created_at,
        )
        for product_idx, quantity in items:
            product = products[product_idx]
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    product_title=product.title,
                    quantity=quantity,
                    unit_price=product.price,
                )
            )
        order.total = sum(item.quantity * item.unit_price for item in order.items)
        session.add(order)

    await session.commit()


async def run_queries(session):
    for title, sql in QUERIES:
        print(f"\n{title}")
        result = await session.execute(text(sql))
        for row in result:
            print(" | ".join(str(value) for value in row))


async def main():
    engine = create_async_engine(DB_URL)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        await seed(session)

    async with session_factory() as session:
        await run_queries(session)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
