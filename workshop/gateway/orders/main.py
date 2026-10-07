from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
import time

app = FastAPI(title="Orders Mock Service")

class OrderIn(BaseModel):
    customer: str
    item: str
    qty: int = 1

class Order(OrderIn):
    id: int
    status: str = "pending"
    created_at: float

# Mock data
ORDERS: List[dict] = [
    {"id": 1, "customer": "alice", "item": "laptop", "qty": 1, "status": "shipped", "created_at": time.time()},
    {"id": 2, "customer": "bob", "item": "mouse", "qty": 2, "status": "pending", "created_at": time.time()},
    {"id": 3, "customer": "carol", "item": "keyboard", "qty": 1, "status": "delivered", "created_at": time.time()},
]
_next_id = 4

@app.get("/health")
def health():
    return {"service": "orders", "status": "ok"}

@app.get("/orders", response_model=List[Order])
def list_orders():
    return ORDERS

@app.get("/orders/{order_id}", response_model=Order)
def get_order(order_id: int):
    for o in ORDERS:
        if o["id"] == order_id:
            return o
    raise HTTPException(404, "order not found")

@app.post("/orders", response_model=Order, status_code=201)
def create_order(payload: OrderIn):
    global _next_id
    order = {
        "id": _next_id,
        "customer": payload.customer,
        "item": payload.item,
        "qty": payload.qty,
        "status": "pending",
        "created_at": time.time(),
    }
    ORDERS.append(order)
    _next_id += 1
    return order
