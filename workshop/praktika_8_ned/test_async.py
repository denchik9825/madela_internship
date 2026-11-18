import asyncio

import pytest
import pytest_asyncio
import task6
import task8
import task9
import task10
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from redis.exceptions import RedisError
from starlette.requests import Request
from starlette.responses import Response


class BrokenRedis:
    async def ping(self):
        raise RedisError("redis недоступен")


def make_request(client_id: str) -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/products",
            "headers": [(b"x-client-id", client_id.encode())],
            "client": ("127.0.0.1", 50000),
        }
    )


@pytest.fixture(autouse=True)
def clear_sent_emails():
    task9.SENT_EMAILS.clear()
    yield
    task9.SENT_EMAILS.clear()


@pytest_asyncio.fixture
async def email_client():
    transport = ASGITransport(app=task9.app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as client:
        yield client


async def test_cache_set_and_get(fake_redis):
    await task8.cache_set(fake_redis, "user:1", {"name": "Иван"}, ttl=60)

    assert await task8.cache_get(fake_redis, "user:1") == {"name": "Иван"}


async def test_cache_get_missing(fake_redis):
    assert await task8.cache_get(fake_redis, "user:999") is None


async def test_cache_set_passes_ttl(fake_redis):
    await task8.cache_set(fake_redis, "user:1", {"name": "Иван"}, ttl=60)

    assert await fake_redis.ttl("user:1") == 60


async def test_cache_delete_by_pattern(fake_redis):
    await task8.cache_set(fake_redis, "products:1", {"id": 1}, ttl=60)
    await task8.cache_set(fake_redis, "products:2", {"id": 2}, ttl=60)
    await task8.cache_set(fake_redis, "users:1", {"id": 1}, ttl=60)

    await task8.cache_delete(fake_redis, "products:*")

    assert await task8.cache_get(fake_redis, "products:1") is None
    assert await task8.cache_get(fake_redis, "products:2") is None
    assert await task8.cache_get(fake_redis, "users:1") == {"id": 1}


async def test_invalidate_products_cache(fake_redis):
    await fake_redis.set("products:0:10", "[]")
    await fake_redis.set("products:10:10", "[]")
    await fake_redis.set("users:1", "{}")

    await task6.invalidate_products_cache(fake_redis)

    assert "products:0:10" not in fake_redis.storage
    assert "products:10:10" not in fake_redis.storage
    assert "users:1" in fake_redis.storage


async def test_gather_writes_many_keys(fake_redis):
    await asyncio.gather(
        *[
            task8.cache_set(fake_redis, f"item:{index}", {"id": index}, 60)
            for index in range(10)
        ]
    )

    keys = [key for key in fake_redis.storage if key.startswith("item:")]
    assert len(keys) == 10


async def test_send_email(monkeypatch):
    monkeypatch.setattr(task9, "EMAIL_DELAY", 0)

    await task9.send_email("ivan@example.com", 42)

    assert len(task9.SENT_EMAILS) == 1
    assert task9.SENT_EMAILS[0]["email"] == "ivan@example.com"
    assert task9.SENT_EMAILS[0]["order_id"] == 42
    assert task9.SENT_EMAILS[0]["sent_at"]


async def test_send_email_timeout(monkeypatch):
    monkeypatch.setattr(task9, "EMAIL_DELAY", 1)

    with pytest.raises(TimeoutError):
        await asyncio.wait_for(
            task9.send_email("ivan@example.com", 42),
            timeout=0.01,
        )

    assert task9.SENT_EMAILS == []


async def test_background_task_runs_after_response(email_client, monkeypatch):
    monkeypatch.setattr(task9, "EMAIL_DELAY", 0)

    response = await email_client.post(
        "/orders",
        json={"email": "ivan@example.com", "order_id": 7},
    )

    assert response.status_code == 200
    assert len(task9.SENT_EMAILS) == 1
    assert task9.SENT_EMAILS[0]["order_id"] == 7


async def test_sync_endpoint_waits_for_email(email_client, monkeypatch):
    monkeypatch.setattr(task9, "EMAIL_DELAY", 0)

    response = await email_client.post(
        "/orders/sync",
        json={"email": "ivan@example.com", "order_id": 8},
    )

    assert response.status_code == 200
    assert len(task9.SENT_EMAILS) == 1


async def test_rate_limit_direct(fake_redis, monkeypatch):
    monkeypatch.setattr(task10, "RATE_LIMIT", 2)
    monkeypatch.setattr(task10.time, "time", lambda: 1000.0)
    request = make_request("client-1")

    first = Response()
    await task10.rate_limit(request, first, fake_redis)

    second = Response()
    await task10.rate_limit(request, second, fake_redis)

    assert first.headers["X-RateLimit-Remaining"] == "1"
    assert second.headers["X-RateLimit-Remaining"] == "0"

    with pytest.raises(HTTPException) as error:
        await task10.rate_limit(request, Response(), fake_redis)

    assert error.value.status_code == 429
    assert error.value.headers["Retry-After"] == "10"


async def test_rate_limit_isolated_by_client(fake_redis, monkeypatch):
    monkeypatch.setattr(task10, "RATE_LIMIT", 1)
    monkeypatch.setattr(task10.time, "time", lambda: 1000.0)

    await task10.rate_limit(make_request("client-1"), Response(), fake_redis)

    with pytest.raises(HTTPException):
        await task10.rate_limit(
            make_request("client-1"), Response(), fake_redis
        )

    await task10.rate_limit(make_request("client-2"), Response(), fake_redis)


async def test_rate_limit_through_http(fake_redis, monkeypatch):
    monkeypatch.setattr(task10, "RATE_LIMIT", 2)
    monkeypatch.setattr(task10.time, "time", lambda: 1000.0)
    task10.app.dependency_overrides[task10.get_redis] = lambda: fake_redis
    transport = ASGITransport(app=task10.app)

    try:
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            headers = {"X-Client-Id": "api-client"}
            first = await client.get("/products", headers=headers)
            second = await client.get("/products", headers=headers)
            third = await client.get("/products", headers=headers)
    finally:
        task10.app.dependency_overrides.pop(task10.get_redis, None)

    assert first.status_code == 200
    assert first.headers["X-RateLimit-Remaining"] == "1"
    assert second.status_code == 200
    assert second.headers["X-RateLimit-Remaining"] == "0"
    assert third.status_code == 429
    assert third.json()["detail"] == "слишком много запросов, попробуйте позже"
    assert third.headers["Retry-After"] == "10"


async def test_rate_limit_concurrent_requests(fake_redis, monkeypatch):
    monkeypatch.setattr(task10, "RATE_LIMIT", 3)
    monkeypatch.setattr(task10.time, "time", lambda: 1000.0)
    task10.app.dependency_overrides[task10.get_redis] = lambda: fake_redis
    transport = ASGITransport(app=task10.app)

    try:
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            responses = await asyncio.gather(
                *[
                    client.get(
                        "/products",
                        headers={"X-Client-Id": "burst"},
                    )
                    for _ in range(5)
                ]
            )
    finally:
        task10.app.dependency_overrides.pop(task10.get_redis, None)

    statuses = [response.status_code for response in responses]
    assert statuses.count(200) == 3
    assert statuses.count(429) == 2


async def test_health_when_redis_down():
    task10.app.dependency_overrides[task10.get_redis] = BrokenRedis
    transport = ASGITransport(app=task10.app)

    try:
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            response = await client.get("/health")
    finally:
        task10.app.dependency_overrides.pop(task10.get_redis, None)

    assert response.status_code == 503
    assert response.json() == {"detail": "Redis недоступен"}
