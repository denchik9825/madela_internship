import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.api.routers import api_router
from app.broker.manager import broker_is_ready, broker_start, broker_stop
from app.database.main import engine

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        log.exception("database connection failed")
        raise

    await broker_start()
    try:
        yield
    finally:
        await broker_stop()
        await engine.dispose()


app = FastAPI(title="Payment Service", lifespan=lifespan)

app.include_router(api_router)


@app.get("/health")
async def health():
    return {"status": "ok", "broker": broker_is_ready()}
