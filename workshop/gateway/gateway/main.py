import os
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
import httpx

app = FastAPI(title="Simple API Gateway")

ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8001")
TIMEOUT = 10.0

@app.get("/health")
async def health():
    # check downstream
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{ORDERS_URL}/health")
            orders = r.json() if r.status_code == 200 else {"status": "unreachable"}
    except Exception as e:
        orders = {"status": "down", "error": str(e)}
    return {"gateway": "ok", "orders_service": orders}

@app.get("/")
def index():
    return FileResponse("static/index.html")

async def proxy(method: str, path: str, body=None):
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        r = await client.request(method, f"{ORDERS_URL}{path}", json=body)
        return Response(
            content=r.content,
            status_code=r.status_code,
            media_type=r.headers.get("content-type", "application/json"),
        )

@app.get("/api/orders")
async def list_orders():
    return await proxy("GET", "/orders")

@app.get("/api/orders/{order_id}")
async def get_order(order_id: int):
    return await proxy("GET", f"/orders/{order_id}")

@app.post("/api/orders")
async def create_order(req: Request):
    body = await req.json()
    return await proxy("POST", "/orders", body)

# Gateway docs still available at /docs
