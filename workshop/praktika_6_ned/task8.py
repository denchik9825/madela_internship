import hashlib
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal
from typing import Annotated, AsyncIterator, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import delete, select, text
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

CACHE_PREFIX = "shop:"
PRODUCTS_PREFIX = f"{CACHE_PREFIX}products:"
USERS_PREFIX = f"{CACHE_PREFIX}users:"
ORDERS_PREFIX = f"{CACHE_PREFIX}orders:"

CACHE_TTL_LIST = 60
CACHE_TTL_ITEM = 300

logger = logging.getLogger("task8")

OrderStatus = Literal["new", "paid", "shipped", "delivered", "cancelled"]


class UserCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=6, max_length=100)
    phone: str | None = Field(default=None, max_length=20)


class UserUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=5, max_length=255)
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    password: str | None = Field(default=None, min_length=6, max_length=100)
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


class ProductUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    price: Decimal | None = Field(default=None, gt=0)
    stock: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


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


class OrderUpdate(BaseModel):
    status: OrderStatus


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


class CacheKeyRead(BaseModel):
    key: str
    ttl: int


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


async def cache_get(redis_client: Redis, key: str):
    value = await redis_client.get(key)
    if value is None:
        return None
    return json.loads(value)


async def cache_set(redis_client: Redis, key: str, value, ttl: int) -> None:
    await redis_client.set(
        key,
        json.dumps(value, ensure_ascii=False),
        ex=ttl,
    )


async def cache_delete(redis_client: Redis, *patterns: str) -> None:
    for pattern in patterns:
        keys = [key async for key in redis_client.scan_iter(pattern)]
        if keys:
            await redis_client.delete(*keys)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_async_engine(DB_URL, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    redis_client = Redis.from_url(REDIS_URL, decode_responses=True)

    try:
        async with engine.connect() as conn:
            revision = await conn.scalar(
                text("SELECT version_num FROM alembic_version")
            )
        await redis_client.ping()
    except (SQLAlchemyError, RedisError) as error:
        await redis_client.aclose()
        await engine.dispose()
        raise RuntimeError(
            "проверьте Postgres и Redis, схема поднимается командой "
            "alembic -c alembic_task7.ini upgrade head"
        ) from error

    if revision is None:
        await redis_client.aclose()
        await engine.dispose()
        raise RuntimeError(
            "нет применённых миграций, выполните: "
            "alembic -c alembic_task7.ini upgrade head"
        )

    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.redis = redis_client

    logger.info("Postgres и Redis подключены, версия схемы: %s", revision)
    yield
    logger.info("останавливаем приложение")

    await redis_client.aclose()
    await engine.dispose()


app = FastAPI(title="Shop Cache API", version="1.0.0", lifespan=lifespan)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


def get_redis(request: Request) -> Redis:
    return request.app.state.redis


SessionDep = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]


@app.get("/")
async def root():
    return {"name": "Shop Cache API", "docs": "/docs"}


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


@app.get("/cache", response_model=list[CacheKeyRead])
async def cache_info(redis_client: RedisDep):
    keys = []
    async for key in redis_client.scan_iter(f"{CACHE_PREFIX}*"):
        keys.append({"key": key, "ttl": await redis_client.ttl(key)})
    return sorted(keys, key=lambda item: item["key"])


@app.delete("/cache", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cache(redis_client: RedisDep):
    await cache_delete(redis_client, f"{CACHE_PREFIX}*")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    session: SessionDep,
    redis_client: RedisDep,
):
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
    await cache_delete(redis_client, f"{USERS_PREFIX}*")
    return user


@app.get("/users", response_model=list[UserRead])
async def list_users(
    response: Response,
    session: SessionDep,
    redis_client: RedisDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    cache_key = f"{USERS_PREFIX}list:{offset}:{limit}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    users = (
        await session.scalars(
            select(User).order_by(User.id).offset(offset).limit(limit)
        )
    ).all()

    payload = [
        UserRead.model_validate(user).model_dump(mode="json")
        for user in users
    ]
    await cache_set(redis_client, cache_key, payload, CACHE_TTL_LIST)

    response.headers["X-Cache"] = "MISS"
    return users


@app.get("/users/{user_id}", response_model=UserRead)
async def get_user(
    user_id: int,
    response: Response,
    session: SessionDep,
    redis_client: RedisDep,
):
    cache_key = f"{USERS_PREFIX}item:{user_id}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"пользователь {user_id} не найден",
        )

    await cache_set(
        redis_client,
        cache_key,
        UserRead.model_validate(user).model_dump(mode="json"),
        CACHE_TTL_ITEM,
    )

    response.headers["X-Cache"] = "MISS"
    return user


@app.patch("/users/{user_id}", response_model=UserRead)
async def update_user(
    user_id: int,
    payload: UserUpdate,
    session: SessionDep,
    redis_client: RedisDep,
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"пользователь {user_id} не найден",
        )

    data = payload.model_dump(exclude_unset=True)
    password = data.pop("password", None)
    if password is not None:
        data["password_hash"] = hash_password(password)

    for field, value in data.items():
        setattr(user, field, value)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="пользователь с таким email уже существует",
        )

    await session.refresh(user)
    await cache_delete(redis_client, f"{USERS_PREFIX}*")
    return user


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    session: SessionDep,
    redis_client: RedisDep,
):
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"пользователь {user_id} не найден",
        )

    await session.execute(delete(Order).where(Order.user_id == user_id))
    await session.delete(user)
    await session.commit()

    await cache_delete(
        redis_client,
        f"{USERS_PREFIX}*",
        f"{ORDERS_PREFIX}*",
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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

    await cache_delete(redis_client, f"{PRODUCTS_PREFIX}*")
    return product


@app.get("/products", response_model=list[ProductRead])
async def list_products(
    response: Response,
    session: SessionDep,
    redis_client: RedisDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    is_active: bool | None = Query(default=None),
):
    cache_key = f"{PRODUCTS_PREFIX}list:{offset}:{limit}:{is_active}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    query = select(Product).order_by(Product.id)
    if is_active is not None:
        query = query.where(Product.is_active.is_(is_active))

    products = (
        await session.scalars(query.offset(offset).limit(limit))
    ).all()

    payload = [
        ProductRead.model_validate(product).model_dump(mode="json")
        for product in products
    ]
    await cache_set(redis_client, cache_key, payload, CACHE_TTL_LIST)

    response.headers["X-Cache"] = "MISS"
    return products


@app.get("/products/{product_id}", response_model=ProductRead)
async def get_product(
    product_id: int,
    response: Response,
    session: SessionDep,
    redis_client: RedisDep,
):
    cache_key = f"{PRODUCTS_PREFIX}item:{product_id}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"товар {product_id} не найден",
        )

    await cache_set(
        redis_client,
        cache_key,
        ProductRead.model_validate(product).model_dump(mode="json"),
        CACHE_TTL_ITEM,
    )

    response.headers["X-Cache"] = "MISS"
    return product


@app.patch("/products/{product_id}", response_model=ProductRead)
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    session: SessionDep,
    redis_client: RedisDep,
):
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"товар {product_id} не найден",
        )

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)

    await session.commit()
    await session.refresh(product)

    await cache_delete(redis_client, f"{PRODUCTS_PREFIX}*")
    return product


@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: int,
    session: SessionDep,
    redis_client: RedisDep,
):
    product = await session.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"товар {product_id} не найден",
        )

    await session.delete(product)
    await session.commit()

    await cache_delete(redis_client, f"{PRODUCTS_PREFIX}*")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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

    await cache_delete(
        redis_client,
        f"{PRODUCTS_PREFIX}*",
        f"{ORDERS_PREFIX}*",
    )
    return order


@app.get("/orders", response_model=list[OrderRead])
async def list_orders(
    response: Response,
    session: SessionDep,
    redis_client: RedisDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: int | None = Query(default=None),
    order_status: OrderStatus | None = Query(default=None, alias="status"),
):
    cache_key = (
        f"{ORDERS_PREFIX}list:{offset}:{limit}:{user_id}:{order_status}"
    )
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    query = select(Order).order_by(Order.created_at.desc())
    if user_id is not None:
        query = query.where(Order.user_id == user_id)
    if order_status is not None:
        query = query.where(Order.status == order_status)

    orders = (
        await session.scalars(query.offset(offset).limit(limit))
    ).all()

    payload = [
        OrderRead.model_validate(order).model_dump(mode="json")
        for order in orders
    ]
    await cache_set(redis_client, cache_key, payload, CACHE_TTL_LIST)

    response.headers["X-Cache"] = "MISS"
    return orders


@app.get("/orders/{order_id}", response_model=OrderRead)
async def get_order(
    order_id: int,
    response: Response,
    session: SessionDep,
    redis_client: RedisDep,
):
    cache_key = f"{ORDERS_PREFIX}item:{order_id}"
    cached = await cache_get(redis_client, cache_key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"заказ {order_id} не найден",
        )

    await cache_set(
        redis_client,
        cache_key,
        OrderRead.model_validate(order).model_dump(mode="json"),
        CACHE_TTL_ITEM,
    )

    response.headers["X-Cache"] = "MISS"
    return order


@app.patch("/orders/{order_id}", response_model=OrderRead)
async def update_order(
    order_id: int,
    payload: OrderUpdate,
    session: SessionDep,
    redis_client: RedisDep,
):
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"заказ {order_id} не найден",
        )

    order.status = payload.status
    await session.commit()

    await cache_delete(redis_client, f"{ORDERS_PREFIX}*")
    return order


@app.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order(
    order_id: int,
    session: SessionDep,
    redis_client: RedisDep,
):
    order = await session.get(Order, order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"заказ {order_id} не найден",
        )

    await session.delete(order)
    await session.commit()

    await cache_delete(redis_client, f"{ORDERS_PREFIX}*")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run("task8:app", host="0.0.0.0", port=8002)
