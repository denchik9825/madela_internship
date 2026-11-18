import asyncio
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    select,
)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    selectinload,
)

DB_URL = "postgresql+asyncpg://app:app@localhost:5432/shop"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    orders: Mapped[list["Order"]] = relationship(back_populates="user")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_products_price"),
        CheckConstraint("stock >= 0", name="ck_products_stock"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    stock: Mapped[int] = mapped_column(default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (CheckConstraint("total >= 0", name="ck_orders_total"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default="new", server_default="new"
    )
    total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", lazy="selectin"
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_order_items_order_product"),
        CheckConstraint("quantity > 0", name="ck_order_items_quantity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[int]
    product_title: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped["Order"] = relationship(back_populates="items")


async def create_order(session, user, products):
    order = Order(user=user)
    for product, quantity in products:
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
    return order


async def main():
    engine = create_async_engine(DB_URL)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        user = User(
            email="ivan@example.com",
            full_name="Иван Петров",
            password_hash="hash",
            phone="+79990000000",
        )
        keyboard = Product(title="Клавиатура", price=Decimal("4500.00"), stock=10)
        mouse = Product(title="Мышь", price=Decimal("1500.00"), stock=25)
        session.add_all([user, keyboard, mouse])
        await session.commit()

    async with session_factory() as session:
        user = await session.get(User, 1)
        keyboard = await session.get(Product, 1)
        mouse = await session.get(Product, 2)
        order = await create_order(
            session, user, [(keyboard, 1), (mouse, 2)]
        )
        print(f"создан заказ {order.id} на сумму {order.total}")

    async with session_factory() as session:
        result = await session.scalars(
            select(Order).options(
                selectinload(Order.user),
                selectinload(Order.items),
            )
        )
        for order in result.all():
            print(f"заказ {order.id}, клиент: {order.user.full_name}, статус: {order.status}")
            for item in order.items:
                print(
                    f"  {item.product_title}: {item.quantity} x {item.unit_price}"
                )
            print(f"  итого: {order.total}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
