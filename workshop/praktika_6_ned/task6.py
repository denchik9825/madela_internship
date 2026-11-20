import hashlib
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from typing import Annotated, AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from task1 import Base, Order, OrderItem, Product, User

DB_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://app:app@localhost:5432/shop",
)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 60
PRODUCTS_CACHE_PREFIX = "products:"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("task6")


class UserCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=6, max_length=100)
    phone: str | None = Field(default=None, max_length=20)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    phone: str | None
    created_at: datetime


class ProductCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    price: Decimal = Field(gt=0)
    stock: int = Field(default=0, ge=0)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    price: Decimal
    stock: int
    is_active: bool
    created_at: datetime


class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class OrderCreate(BaseModel):
    user_id: int
    items: list[OrderItemCreate] = Field(min_length=1)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_title: str
    quantity: int
    unit_price: Decimal


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: str
    total: Decimal
    created_at: datetime
    items: list[OrderItemRead]


class HealthRead(BaseModel):
    status: str
    postgres: str
    redis: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_async_engine(DB_URL, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    redis_client = Redis.from_url(REDIS_URL, decode_responses=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await redis_client.ping()

    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.redis = redis_client

    logger.info("Postgres и Redis подключены")
    yield
    logger.info("останавливаем приложение")

    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(title="Shop API", version="1.0.0", lifespan=lifespan)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


def get_redis(request: Request) -> Redis:
    return request.app.state.redis


SessionDep = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


async def invalidate_products_cache(redis_client: Redis) -> None:
    keys = [
        key
        async for key in redis_client.scan_iter(f"{PRODUCTS_CACHE_PREFIX}*")
    ]
    if keys:
        await redis_client.delete(*keys)


@app.get("/")
async def root():
    return {"name": "Shop API", "docs": "/docs"}


@app.get("/health", response_model=HealthRead)
async def health(session: SessionDep, redis_client: RedisDep):
    postgres_status = "ok"
    redis_status = "ok"

    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        postgres_status = "error"

    try:
        await redis_client.ping()
    except RedisError:
        redis_status = "error"

    if postgres_status != "ok" or redis_status != "ok":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "error",
                "postgres": postgres_status,
                "redis": redis_status,
            },
        )

    return {"status": "ok", "postgres": postgres_status, "redis": redis_status}


@app.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(payload: UserCreate, session: SessionDep):
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        phone=payload.phone,
    )
    session.add(user)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="пользователь с таким email уже существует",
        )

    await session.refresh(user)
    return user


@app.get("/users/{user_id}", response_model=UserRead)
async def get_user(user_id: int, session: SessionDep):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"пользователь {user_id} не найден",
        )
    return user


@app.post(
    "/products",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    payload: ProductCreate,
    session: SessionDep,
    redis_client: RedisDep,
):
    product = Product(
        title=payload.title,
        description=payload.description,
        price=payload.price,
        stock=payload.stock,
    )
    session.add(product)
    await session.commit()
    await session.refresh(product)

    await invalidate_products_cache(redis_client)
    return product


@app.get("/products", response_model=list[ProductRead])
async def list_products(
    session: SessionDep,
    redis_client: RedisDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    cache_key = f"{PRODUCTS_CACHE_PREFIX}{offset}:{limit}"

    cached = await redis_client.get(cache_key)
    if cached is not None:
        return json.loads(cached)

    products = (
        await session.scalars(
            select(Product).order_by(Product.id).offset(offset).limit(limit)
        )
    ).all()

    payload = [
        ProductRead.model_validate(product).model_dump(mode="json")
        for product in products
    ]
    await redis_client.set(
        cache_key,
        json.dumps(payload, ensure_ascii=False),
        ex=CACHE_TTL,
    )

    return products


@app.get("/products/{product_id}", response_model=ProductRead)
async def get_product(product_id: int, session: SessionDep):
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"товар {product_id} не найден",
        )
    return product


@app.post("/orders", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: OrderCreate,
    session: SessionDep,
    redis_client: RedisDep,
):
    product_ids = [item.product_id for item in payload.items]
    if len(product_ids) != len(set(product_ids)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="один товар указан в заказе несколько раз",
        )

    async with session.begin():
        user = await session.get(User, payload.user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"пользователь {payload.user_id} не найден",
            )

        products = (
            await session.scalars(
                select(Product)
                .where(Product.id.in_(product_ids))
                .with_for_update()
            )
        ).all()
        products_by_id = {product.id: product for product in products}

        order = Order(user_id=user.id, status="new", total=Decimal("0"))

        for item in payload.items:
            product = products_by_id.get(item.product_id)
            if product is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"товар {item.product_id} не найден",
                )
            if not product.is_active:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"товар «{product.title}» недоступен",
                )
            if product.stock < item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"товара «{product.title}» осталось только "
                        f"{product.stock} шт."
                    ),
                )

            product.stock -= item.quantity
            order.items.append(
                OrderItem(
                    product_id=product.id,
                    product_title=product.title,
                    quantity=item.quantity,
                    unit_price=product.price,
                )
            )

        order.total = sum(
            (item.quantity * item.unit_price for item in order.items),
            Decimal("0"),
        )
        session.add(order)

    await invalidate_products_cache(redis_client)
    return order


@app.get("/orders/{order_id}", response_model=OrderRead)
async def get_order(order_id: int, session: SessionDep):
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"заказ {order_id} не найден",
        )
    return order


@app.get("/users/{user_id}/orders", response_model=list[OrderRead])
async def get_user_orders(user_id: int, session: SessionDep):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"пользователь {user_id} не найден",
        )

    orders = (
        await session.scalars(
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc())
        )
    ).all()
    return orders


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("task6:app", host="0.0.0.0", port=8000)
