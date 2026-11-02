import os
from fastapi import FastAPI, Request, Response, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
import httpx
from typing import Optional, Annotated

app = FastAPI(title="Simple API Gateway")

ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8001")
CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8002")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8003")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://localhost:8004")
NOTIFICATION_URL = os.getenv("NOTIFICATION_URL", "http://localhost:8005")
TIMEOUT = 120.0  # сага ждёт до 30 с на этап: 10 с давали 502 на медленном резерве


@app.get("/health")
async def health():
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            response = await c.get(f"{ORDERS_URL}/health")
            orders = response.json() if response.status_code == 200 else {"status": "unreachable"}
    except Exception as e:
        orders = {"status": "down", "error": str(e)}
    return {"gateway": "ok", "orders": orders}


async def proxy(method: str, url_service: str, path: str, params: Optional[dict] = None, body=None,
                headers: Optional[dict] = None):
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            r = await c.request(method, f"{url_service}{path}", json=body, params=params, headers=headers)
        extra = {}
        if "idempotent-replayed" in r.headers:
            extra["Idempotent-Replayed"] = r.headers["idempotent-replayed"]
        return Response(
            content=r.content,
            status_code=r.status_code,
            media_type=r.headers.get("content-type", "application/json"),
            headers=extra or None,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Downstream service error: {str(e)}")


# Serve the UI
@app.get("/")
async def read_index():
    return FileResponse('static/index.html')


# Orders Service
@app.get("/api/orders/{order_id}", summary="Получить данные заказа", tags=["Orders"])
async def get_order(order_id: int):
    return await proxy(method="GET", url_service=ORDERS_URL, path=f"/orders/{order_id}")


@app.post("/api/orders", summary="Создать заказ", tags=["Orders"])
async def create_order(req: Request):
    body = await req.json()
    key = req.headers.get("Idempotency-Key")
    return await proxy(
        method="POST",
        url_service=ORDERS_URL,
        path=f"/orders",
        body=body,
        headers={"Idempotency-Key": key} if key else None,
    )


@app.post("/api/orders/{order_id}/cancel", summary="Отменить заказ", tags=["Orders"])
async def cancel_order(req: Request, order_id: int):
    body = await req.json()
    return await proxy(method="POST", url_service=ORDERS_URL, path=f"/orders/{order_id}/cancel", body=body)


# Catalog Service
@app.get("/api/products", summary="Получить каталог товаров", tags=["Catalog"])
async def get_products(page: Annotated[int, Query(ge=1)] = 1, size: Annotated[int, Query(ge=1, le=100)] = 20):
    return await proxy(method="GET", url_service=CATALOG_URL, path="/products", params={"page": page, "size": size})


@app.get("/api/products/{product_id}", summary="Получить товар", tags=["Catalog"])
async def get_product(product_id: int):
    return await proxy(method="GET", url_service=CATALOG_URL, path=f"/products/{product_id}")


@app.post("/api/products", summary="Создать товар", tags=["Catalog"])
async def create_product(req: Request):
    data = await req.json()
    return await proxy(method="POST", url_service=CATALOG_URL, path=f"/products", body=data)


@app.put("/api/products/{product_id}", summary="Изменить товар", tags=["Catalog"])
async def update_product(req: Request, product_id: int):
    body = await req.json()
    return await proxy(method="PUT", url_service=CATALOG_URL, path=f"/products/{product_id}", body=body)


# Inventory Service
@app.get("/api/stock/{product_id}", summary="Проверить остаток товаров", tags=["Inventory"])
async def get_stock(product_id: int):
    return await proxy(method="GET", url_service=INVENTORY_URL, path=f"/stock/{product_id}")


@app.post("/api/stock/reserve", summary="Предварительно зарезервировать товар", tags=["Inventory"])
async def reserve_product(req: Request):
    body = await req.json()
    return await proxy(method="POST", url_service=INVENTORY_URL, path=f"/stock/reserve", body=body)


@app.post("/api/stock/commit", summary="Подтвердить резервацию товара после оплаты", tags=["Inventory"])
async def commit_stock(req: Request):
    body = await req.json()
    return await proxy(method="POST", url_service=INVENTORY_URL, path=f"/stock/commit", body=body)


@app.post("/api/stock/release", summary="Отменить резервацию товаров", tags=["Inventory"])
async def release_product(req: Request):
    body = await req.json()
    return await proxy(method="POST", url_service=INVENTORY_URL, path=f"/stock/release", body=body)


# Payments Service
@app.get("/api/payments/{product_id}", summary="Получить статус оплаты", tags=["Payment"])
async def get_payments(product_id: int):
    return await proxy(method="GET", url_service=PAYMENT_URL, path=f"/payments/{product_id}")


@app.post("/api/payments", summary="Оплатить товар", tags=["Payment"])
async def create_payment(req: Request):
    body = await req.json()
    return await proxy(method="POST", url_service=PAYMENT_URL, path=f"/payments", body=body)


@app.post("/api/payments/{payment_id}/refund", summary="Отменить оплату", tags=["Payment"])
async def refund_payment(req: Request, payment_id: int):
    body = await req.json()
    return await proxy(method="POST", url_service=PAYMENT_URL, path=f"/payments/{payment_id}/refund", body=body)


# Notification Service
@app.get("/api/notifications", summary="Получить уведомления", tags=["Notifications"])
async def get_notifications():
    return await proxy(method="GET", url_service=NOTIFICATION_URL, path="/notifications")