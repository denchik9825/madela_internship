import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Annotated, AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from redis.asyncio import Redis
from redis.exceptions import RedisError

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
RATE_LIMIT = 5
RATE_WINDOW = 10

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("task10")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
    await redis_client.ping()
    app.state.redis = redis_client

    logger.info("Redis подключён")
    yield

    await redis_client.aclose()
    logger.info("Redis отключён")


app = FastAPI(title="Rate Limit API", lifespan=lifespan)


def get_redis(request: Request) -> Redis:
    return request.app.state.redis


RedisDep = Annotated[Redis, Depends(get_redis)]


async def rate_limit(
    request: Request,
    response: Response,
    redis_client: RedisDep,
) -> None:
    client_id = request.headers.get("X-Client-Id")
    if client_id is None:
        client_id = request.client.host if request.client else "unknown"

    window_number = int(time.time()) // RATE_WINDOW
    key = f"rate:{client_id}:{window_number}"

    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, RATE_WINDOW)

    ttl = await redis_client.ttl(key)
    remaining = max(RATE_LIMIT - count, 0)

    response.headers["X-RateLimit-Limit"] = str(RATE_LIMIT)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    response.headers["X-RateLimit-Reset"] = str(ttl)

    if count > RATE_LIMIT:
        raise HTTPException(
            status_code=429,
            detail="слишком много запросов, попробуйте позже",
            headers={
                "Retry-After": str(ttl),
                "X-RateLimit-Limit": str(RATE_LIMIT),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(ttl),
            },
        )


@app.get("/")
async def root():
    return {"name": "Rate Limit API", "limit": RATE_LIMIT, "window": RATE_WINDOW}


@app.get("/health")
async def health(redis_client: RedisDep):
    try:
        await redis_client.ping()
    except RedisError:
        raise HTTPException(status_code=503, detail="Redis недоступен")
    return {"status": "ok", "redis": "ok"}


@app.get("/products", dependencies=[Depends(rate_limit)])
async def list_products():
    return [
        {"id": 1, "title": "Клавиатура", "price": "4500.00"},
        {"id": 2, "title": "Мышь", "price": "1500.00"},
    ]


@app.post("/orders", dependencies=[Depends(rate_limit)])
async def create_order():
    return {"status": "заказ принят"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("task10:app", host="0.0.0.0", port=8004)
