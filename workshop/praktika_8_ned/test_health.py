import task6
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError


class BrokenSession:
    async def execute(self, *args, **kwargs):
        raise SQLAlchemyError("postgres недоступен")


class BrokenRedis:
    async def ping(self):
        raise RedisError("redis недоступен")


def test_root(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"name": "Shop API", "docs": "/docs"}


def test_health_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "postgres": "ok",
        "redis": "ok",
    }


def test_health_postgres_error(client):
    task6.app.dependency_overrides[task6.get_session] = BrokenSession

    try:
        response = client.get("/health")
    finally:
        task6.app.dependency_overrides.pop(task6.get_session, None)

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "error",
        "postgres": "error",
        "redis": "ok",
    }


def test_health_redis_error(client):
    task6.app.dependency_overrides[task6.get_redis] = BrokenRedis

    try:
        response = client.get("/health")
    finally:
        task6.app.dependency_overrides.pop(task6.get_redis, None)

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "error",
        "postgres": "ok",
        "redis": "error",
    }
