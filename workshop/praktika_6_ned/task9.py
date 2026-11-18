import asyncio
import logging
from datetime import datetime

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("task9")

EMAIL_DELAY = 2
SENT_EMAILS: list[dict] = []

app = FastAPI(title="Email Background Tasks")


class OrderCreate(BaseModel):
    email: str
    order_id: int


async def send_email(email: str, order_id: int) -> None:
    await asyncio.sleep(EMAIL_DELAY)
    SENT_EMAILS.append(
        {
            "email": email,
            "order_id": order_id,
            "sent_at": datetime.now().isoformat(timespec="seconds"),
        }
    )
    logger.info("письмо по заказу %s отправлено на %s", order_id, email)


@app.post("/orders")
async def create_order(
    payload: OrderCreate,
    background_tasks: BackgroundTasks,
):
    background_tasks.add_task(send_email, payload.email, payload.order_id)
    return {
        "status": "заказ принят",
        "order_id": payload.order_id,
        "email": payload.email,
    }


@app.post("/orders/sync")
async def create_order_sync(payload: OrderCreate):
    await send_email(payload.email, payload.order_id)
    return {
        "status": "заказ принят после отправки письма",
        "order_id": payload.order_id,
    }


@app.get("/emails")
async def list_emails():
    return SENT_EMAILS


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("task9:app", host="0.0.0.0", port=8003)
