import os
import threading
import time

from fastapi import FastAPI, Request, Response, HTTPException, Query, Depends
from fastapi.responses import FileResponse, JSONResponse
import httpx
from typing import Optional, Annotated

from service import check_auth, _headers_from_claims, _optional_json, check_role, _forward_cookie

app = FastAPI(title="Simple API Gateway")

AUTH_URL = os.getenv("AUTH_URL", "http://localhost:8006")
AUTH_PREFIX = os.getenv("AUTH_PREFIX", "/api/auth")
ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8001")
CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8002")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8003")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://localhost:8004")
NOTIFICATION_URL = os.getenv("NOTIFICATION_URL", "http://localhost:8005")
TIMEOUT = 120.0  # сага ждёт до 30 с на этап: 10 с давали 502 на медленном резерве

RATE_LIMIT_PER_MINUTE = 50

_rate_store = {}            # (ip, path, minute) -> count
_rate_lock = threading.Lock()
_last_minute = int(time.time() // 60)

def _client_ip(req: Request):
    ip = req.headers.get("X-Forwarded-For")
    if ip:
        return ip.split(",")[0].strip()
    return req.client.host if req.client else "unknown"

@app.middleware("http")
async def rate_limit(request: Request, call_next):
    path = (request.url.path or "/")
    if not path.startswith("/api/"):
        return await call_next(request)
    now = int(time.time())
    minute = int(now // 60)
    ip = _client_ip(request)
    key = (ip, path, minute)
    with _rate_lock:
        global _last_minute
        if minute != _last_minute:
            for k in [k for k in _rate_store.keys() if k[2] != minute]:
                _rate_store.pop(k, None)
            _last_minute = minute
        cnt = _rate_store.get(key, 0) + 1
        _rate_store[key] = cnt

        if cnt > RATE_LIMIT_PER_MINUTE:
            retry_after = int(60 - (now % 60))
            return JSONResponse(
                status_code=429,
                content={"detail": "Too Many Requests. Try again later."},
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(RATE_LIMIT_PER_MINUTE),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(retry_after),
                },
            )

        resp = await call_next(request)
        remaining = max(RATE_LIMIT_PER_MINUTE - cnt, 0)
        resp.headers["X-RateLimit-Limit"] = str(RATE_LIMIT_PER_MINUTE)
        resp.headers["X-RateLimit-Remaining"] = str(remaining)
        resp.headers["X-RateLimit-Reset"] = str(int(60 - (now % 60)))
        return resp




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
        response = Response(
            content=r.content,
            status_code=r.status_code,
            media_type=r.headers.get("content-type", "application/json"),
        )
        if "idempotent-replayed" in r.headers:
            response.headers["Idempotent-Replayed"] = r.headers["idempotent-replayed"]
        # Set-Cookie может быть несколько — каждый добавляем отдельным заголовком.
        for cookie in r.headers.get_list("set-cookie"):
            response.headers.append("set-cookie", cookie)
        return response
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Downstream service error: {str(e)}")


# Serve the UI
@app.get("/")
async def read_index():
    return FileResponse('static/index.html')


# Orders Service
@app.get("/api/orders/{order_id}", summary="Получить данные заказа", tags=["Orders"])
async def get_order(order_id: int, claims: Annotated[dict, Depends(check_auth)]):
    return await proxy(
        method="GET",
        url_service=ORDERS_URL,
        path=f"/orders/{order_id}",
        headers=_headers_from_claims(claims),
    )


@app.post("/api/orders", summary="Создать заказ", tags=["Orders"])
async def create_order(req: Request, claims: Annotated[dict, Depends(check_auth)]):
    body = await req.json()
    headers = _headers_from_claims(claims)
    key = req.headers.get("Idempotency-Key")
    if key:
        headers["Idempotency-Key"] = key
    return await proxy(
        method="POST",
        url_service=ORDERS_URL,
        path=f"/orders",
        body=body,
        headers=headers or None,
    )


@app.post("/api/orders/{order_id}/cancel", summary="Отменить заказ", tags=["Orders"])
async def cancel_order(req: Request, order_id: int, claims: Annotated[dict, Depends(check_auth)]):
    body = await _optional_json(req)
    headers = _headers_from_claims(claims)
    key = req.headers.get("Idempotency-Key")
    if key:
        headers["Idempotency-Key"] = key
    return await proxy(
        method="POST",
        url_service=ORDERS_URL,
        path=f"/orders/{order_id}/cancel",
        body=body,
        headers=headers or None,
    )


# Catalog Service
@app.get("/api/products", summary="Получить каталог товаров", tags=["Catalog"])
async def get_products(page: Annotated[int, Query(ge=1)] = 1, size: Annotated[int, Query(ge=1, le=100)]= 20):
    return await proxy(method="GET", url_service=CATALOG_URL, path="/products", params={"page": page, "size": size})


@app.get("/api/products/{product_id}", summary="Получить товар", tags=["Catalog"])
async def get_product(product_id: int):
    return await proxy(method="GET", url_service=CATALOG_URL, path=f"/products/{product_id}")


@app.post("/api/products", summary="Создать товар", tags=["Catalog"])
async def create_product(req: Request, _:Annotated[dict, Depends(check_role)]):
    data = await req.json()
    return await proxy(method="POST", url_service=CATALOG_URL, path=f"/products", body=data)


@app.put("/api/products/{product_id}", summary="Изменить товар", tags=["Catalog"])
async def update_product(req: Request, product_id: int, _:Annotated[dict, Depends(check_role)]):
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
@app.get("/api/payments/{payment_id}", summary="Получить статус оплаты", tags=["Payment"])
async def get_payments(payment_id: str):
    return await proxy(method="GET", url_service=PAYMENT_URL, path=f"/payments/{payment_id}")


@app.post("/api/payments", summary="Оплатить товар", tags=["Payment"])
async def create_payment(req: Request):
    body = await req.json()
    key = req.headers.get("Idempotency-Key")
    return await proxy(
        method="POST",
        url_service=PAYMENT_URL,
        path="/payments",
        body=body,
        headers={"Idempotency-Key": key} if key else None,
    )


@app.post("/api/payments/{payment_id}/refund", summary="Отменить оплату", tags=["Payment"])
async def refund_payment(req: Request, payment_id: str, _:Annotated[dict, Depends(check_role)]):
    body = await _optional_json(req)
    return await proxy(method="POST", url_service=PAYMENT_URL, path=f"/payments/{payment_id}/refund", body=body)

# Auth Service
@app.post("/api/auth/login", summary="Войти", tags=["Auth"])
async def auth_login(req: Request):
    body = await req.json()
    return await proxy("POST", AUTH_URL, f"{AUTH_PREFIX}/login", body=body)


@app.post("/api/auth/register", summary="Зарегистрироваться", tags=["Auth"])
async def auth_register(req: Request):
    body = await req.json()
    return await proxy("POST", AUTH_URL, f"{AUTH_PREFIX}/register", body=body)


@app.post("/api/auth/logout", summary="Выйти", tags=["Auth"])
async def auth_logout(req: Request):
    return await proxy(
        "POST", AUTH_URL, f"{AUTH_PREFIX}/logout",
        body={}, headers=_forward_cookie(req),
    )


@app.post("/api/auth/refresh", summary="Обновить access-токен", tags=["Auth"])
async def auth_refresh(req: Request):
    return await proxy(
        "POST", AUTH_URL, f"{AUTH_PREFIX}/refresh",
        body={}, headers=_forward_cookie(req),
    )