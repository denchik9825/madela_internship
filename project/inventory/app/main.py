from fastapi import FastAPI
from contextlib import asynccontextmanager
import logging

from app.api.routers import api_router
from app.broker import state
from app.broker.manager import broker_start, broker_stop
from app.redis_client import redis

from redis.exceptions import ConnectionError as RedisConnectionError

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
        raise RuntimeError("Failed to connect to Redis") from e
    try:
        yield
    finally:
        try:
            await broker_stop()
        except Exception:
            log.exception("broker_stop failed")


app = FastAPI(title="Inventory Service", lifespan=lifespan)

app.include_router(api_router)


@app.get("/health")
async def health():
    return {"status": "ok", "broker": state.broker_ready}