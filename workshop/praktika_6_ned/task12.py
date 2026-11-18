import logging
import time

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("task12")

VERSION = "1.0.0"
START_TIME = time.time()

REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Количество HTTP-запросов",
    ["method", "path", "status"],
)
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Время обработки HTTP-запроса",
    ["method", "path"],
)
REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Запросы, которые сейчас обрабатываются",
)
ORDERS_CREATED = Counter(
    "orders_created_total",
    "Сколько заказов создано",
)
APP_INFO = Info("shop_app", "Информация о приложении")
APP_INFO.info({"version": VERSION})

app = FastAPI(title="Metrics API")


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)

    REQUESTS_IN_PROGRESS.inc()
    started = time.perf_counter()

    try:
        response = await call_next(request)
    except Exception:
        route = request.scope.get("route")
        path = getattr(route, "path", "unmatched")
        REQUESTS_TOTAL.labels(
            method=request.method,
            path=path,
            status="500",
        ).inc()
        raise
    finally:
        REQUESTS_IN_PROGRESS.dec()

    duration = time.perf_counter() - started
    route = request.scope.get("route")
    path = getattr(route, "path", "unmatched")

    REQUESTS_TOTAL.labels(
        method=request.method,
        path=path,
        status=str(response.status_code),
    ).inc()
    REQUEST_DURATION.labels(method=request.method, path=path).observe(duration)

    return response


@app.get("/")
async def root():
    return {"name": "Metrics API", "docs": "/docs", "metrics": "/metrics"}


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": VERSION,
        "uptime_seconds": round(time.time() - START_TIME, 1),
    }


@app.get("/products")
async def list_products():
    return [
        {"id": 1, "title": "Клавиатура", "price": "4500.00"},
        {"id": 2, "title": "Мышь", "price": "1500.00"},
    ]


@app.post("/orders", status_code=201)
async def create_order():
    ORDERS_CREATED.inc()
    logger.info("заказ создан")
    return {"status": "заказ принят"}


@app.get("/metrics")
async def metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("task12:app", host="0.0.0.0", port=8006)
