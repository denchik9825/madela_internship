import asyncio
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from task1 import Base, Order, OrderItem, Product, User

DB_URL = "postgresql+asyncpg://app:app@localhost:5432/shop"


async def seed(session):
    user = User(
        email="anna@example.com",
        full_name="Анна Смирнова",
        password_hash="hash",
        phone="+79001111111",
    )
    products = [
        Product(title="Клавиатура", price=Decimal("4500.00"), stock=5),
        Product(title="Мышь", price=Decimal("1500.00"), stock=10),
        Product(title="Монитор", price=Decimal("25000.00"), stock=1),
    ]
    session.add(user)
    session.add_all(products)
    await session.commit()


async def rollback_example(session_factory):
    print("\n1. Транзакция с rollback")

    async with session_factory() as session:
        try:
            async with session.begin():
                user = await session.scalar(
                    select(User).where(User.email == "anna@example.com")
                )
                keyboard = await session.get(Product, 1)

                order = Order(
                    user_id=user.id,
                    status="new",
                    total=keyboard.price,
                )
                session.add(order)
                await session.flush()

                session.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=keyboard.id,
                        product_title=keyboard.title,
                        quantity=1,
                        unit_price=keyboard.price,
                    )
                )
                keyboard.stock -= 1
                await session.flush()

                raise RuntimeError("оплата не прошла")
        except RuntimeError as error:
            print(f"ошибка: {error}")
            print("транзакция отменена целиком")

        orders_count = await session.scalar(select(func.count()).select_from(Order))
        items_count = await session.scalar(
            select(func.count()).select_from(OrderItem)
        )
        await session.refresh(keyboard)

        print(f"заказов в базе: {orders_count}")
        print(f"позиций в базе: {items_count}")
        print(f"остаток «{keyboard.title}»: {keyboard.stock}")


async def savepoint_example(session_factory):
    print("\n2. Транзакция с savepoint")

    async with session_factory() as session:
        accepted = []
        order_id = None

        async with session.begin():
            user = await session.scalar(
                select(User).where(User.email == "anna@example.com")
            )
            products = (
                await session.scalars(select(Product).order_by(Product.id))
            ).all()

            order = Order(user_id=user.id, status="new", total=Decimal("0"))
            session.add(order)
            await session.flush()
            order_id = order.id

            for product, quantity in zip(products, [1, 1, 2]):
                title = product.title
                price = product.price
                try:
                    async with session.begin_nested():
                        product.stock -= quantity
                        session.add(
                            OrderItem(
                                order_id=order.id,
                                product_id=product.id,
                                product_title=title,
                                quantity=quantity,
                                unit_price=price,
                            )
                        )
                        await session.flush()
                except IntegrityError:
                    print(f"позиция «{title}» отклонена: остаток станет отрицательным")
                else:
                    accepted.append((quantity, price))

            order.total = sum(
                (quantity * price for quantity, price in accepted),
                Decimal("0"),
            )

    print(f"заказ {order_id} сохранён, позиций: {len(accepted)}")

    async with session_factory() as session:
        order = await session.get(Order, order_id)
        items = (
            await session.scalars(
                select(OrderItem)
                .where(OrderItem.order_id == order_id)
                .order_by(OrderItem.id)
            )
        ).all()
        products = (
            await session.scalars(select(Product).order_by(Product.id))
        ).all()

        print(f"итого по заказу: {order.total}")
        for item in items:
            print(f"  {item.product_title}: {item.quantity} x {item.unit_price}")
        for product in products:
            print(f"остаток «{product.title}»: {product.stock}")


async def main():
    engine = create_async_engine(DB_URL)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        await seed(session)

    await rollback_example(session_factory)
    await savepoint_example(session_factory)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
