import asyncio
import os
import sys
from fnmatch import fnmatch
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

WEEK6_DIR = Path(__file__).resolve().parents[1] / "praktika_6_ned"
sys.path.insert(0, str(WEEK6_DIR))

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://app:app@localhost:5433/shop_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import task6
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from task1 import Product, User


class FakeRedis:
    def __init__(self):
        self.storage: dict[str, str] = {}
        self.counters: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    def reset(self):
        self.storage.clear()
        self.counters.clear()
        self.ttls.clear()

    async def ping(self):
        return True

    async def get(self, key):
        value = self.storage.get(key)
        if value is not None:
            return value
        if key in self.counters:
            return str(self.counters[key])
        return None

    async def set(self, key, value, ex=None):
        self.storage[key] = value
        if ex is not None:
            self.ttls[key] = int(ex)
        return True

    async def incr(self, key):
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]

    async def expire(self, key, seconds):
        self.ttls[key] = int(seconds)
        return True

    async def ttl(self, key):
        return self.ttls.get(key, -1)

    async def delete(self, *keys):
        removed = 0
        for key in keys:
            found = False
            for store in (self.storage, self.counters, self.ttls):
                if key in store:
                    del store[key]
                    found = True
            if found:
                removed += 1
        return removed

    async def scan_iter(self, match="*"):
        keys = sorted(set(self.storage) | set(self.counters))
        for key in keys:
            if fnmatch(key, match):
                yield key

    async def aclose(self):
        return None


def _new_engine():
    return create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)


def _run(coro):
    return asyncio.run(coro)


async def _ping():
    engine = _new_engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    finally:
        await engine.dispose()


def check_database():
    try:
        _run(_ping())
    except OSError as exc:
        pytest.exit(
            f"нет подключения к тестовой БД {TEST_DATABASE_URL}: {exc}. "
            "Запусти: docker compose -f docker-compose.test.yml up -d",
            returncode=1,
        )


def truncate_database():
    async def _truncate():
        engine = _new_engine()
        try:
            async with engine.begin() as conn:
                await conn.execute(
                    text(
                        "TRUNCATE order_items, orders, users, products "
                        "RESTART IDENTITY CASCADE"
                    )
                )
        finally:
            await engine.dispose()

    _run(_truncate())


def password_hash_of(email):
    async def _fetch():
        engine = _new_engine()
        try:
            async with async_sessionmaker(
                engine, expire_on_commit=False
            )() as session:
                user = await session.scalar(
                    select(User).where(User.email == email)
                )
                return user.password_hash if user else None
        finally:
            await engine.dispose()

    return _run(_fetch())


def deactivate_product(product_id):
    async def _update():
        engine = _new_engine()
        try:
            async with async_sessionmaker(
                engine, expire_on_commit=False
            )() as session:
                product = await session.get(Product, product_id)
                product.is_active = False
                await session.commit()
        finally:
            await engine.dispose()

    _run(_update())


@pytest.fixture(scope="session")
def fake_redis():
    return FakeRedis()


@pytest.fixture(autouse=True)
def clean_redis(fake_redis):
    fake_redis.reset()
    yield
    fake_redis.reset()


@pytest.fixture
def client(fake_redis):
    check_database()

    with (
        mock.patch.object(
            task6.Redis, "from_url", return_value=fake_redis
        ),
        TestClient(task6.app) as test_client,
    ):
        truncate_database()
        yield test_client

    truncate_database()


@pytest.fixture
def db():
    return SimpleNamespace(
        password_hash=password_hash_of,
        deactivate_product=deactivate_product,
    )


@pytest.fixture
def user(client):
    response = client.post(
        "/users",
        json={
            "email": "ivan@example.com",
            "full_name": "Иван Петров",
            "password": "secret123",
            "phone": "+79990000000",
        },
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def product_factory(client):
    def create(**overrides):
        payload = {
            "title": "Клавиатура",
            "description": "механика",
            "price": "4500.00",
            "stock": 10,
            **overrides,
        }
        response = client.post("/products", json=payload)
        assert response.status_code == 201
        return response.json()

    return create


@pytest.fixture
def product(product_factory):
    return product_factory()
