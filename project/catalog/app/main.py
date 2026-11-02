import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.exceptions import ConnectionError as RedisConnectionError

from app.api.products import api_router
from app.broker.manager import broker_start, broker_stop
from app.redis_client import redis

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await broker_start()
    except Exception:
        log.exception("broker_start failed")
        raise
    try:
        await redis.ping()
    except RedisConnectionError as e:
        await broker_stop()
        raise RuntimeError("Failed to connect to Redis") from e
    try:
        yield
    finally:
        await redis.aclose()
        try:
            await broker_stop()
        except Exception:
            log.exception("broker_stop failed")


app = FastAPI(title="Catalog service", lifespan=lifespan)

app.include_router(api_router)