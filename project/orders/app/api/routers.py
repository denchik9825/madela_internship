from app.api.deps import RequesterId
from app.saga.main import checkout_broker
from ..broker.manager import broker_is_ready
from ..models.orders import Order, OrderItem
from app.schemas.main import OrderOut, OrderIn
from app.database.main import get_db
from app.service.services import ServiceOrder, get_order_service

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from typing_extensions import Annotated
from ..service.cancel import cancel_order

api_router = APIRouter()

# статусы, после которых повтор с тем же Idempotency-Key отдаёт сохранённый заказ
TERMINAL_STATUSES = {"completed", "cancelled", "failed"}

@api_router.get("/orders/{order_id}", response_model=OrderOut)
async def get_order_by_id(
    order_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    service: Annotated[ServiceOrder, Depends(get_order_service)],
    requester: RequesterId,
):
    return await service.get_order_id(order_id, session, requester)


@api_router.post("/orders", response_model=OrderOut)
async def create_order(
    payload: OrderIn,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)] = None,
    user_id: Annotated[str | None, Header(alias="X-User-Id", max_length=200)] = None,
    tg_chat_id: Annotated[str | None, Header(alias="X-Chat-Id", max_length=120)] = None,
):
    if not broker_is_ready():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Broker not ready")

    key = (idempotency_key or "").strip() or None

    order = Order(
        user_id= user_id,
        tg_chat_id = tg_chat_id,
        customer= payload.customer,
        saga = [],
        idempotency_key = key,
    )
    order.items = [OrderItem(product_id = item.product_id, qty= item.qty) for item in payload.items]
    session.add(order)

    try:
        await session.flush()
        order.saga = order.saga + [f"1. order {order.id}, and user_id {order.user_id} created PENDING for {payload.customer} (transport=broker: publish order.created, idem={key or 'none'})"]
        await session.commit()
    except IntegrityError:
        await session.rollback()
        if key is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="order insert failed",
            )
        existing = await session.scalar(select(Order).where(Order.idempotency_key == key))
        if existing is None:
            raise

        if existing.status in TERMINAL_STATUSES:
            response.headers["Idempotent-Replayed"] = "true"
            return OrderOut.model_validate(existing)

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": "request with this Idempotency-Key is in progress",
                    "order": existing.id, "status": existing.status},
            headers={"Retry-After": "5", "Location": f"/orders/{existing.id}"},
        )

    return await checkout_broker(session, order, idempotency_key=key)

@api_router.post("/orders/{order_id}/cancel", response_model=OrderOut)
async def cancel_order_endpoint(
    order_id: int,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db)],
    requester: RequesterId,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", max_length=200)
    ] = None,
):
    if not broker_is_ready():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Broker not ready")

    # владелец и блокировка — одним запросом
    order = await session.scalar(
        select(Order)
        .where(Order.id == order_id, Order.user_id == requester)
        .with_for_update()
    )
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Заказ не найден")

    if order.status == "cancelled":
        response.headers["Idempotent-Replayed"] = "true"
        return OrderOut.model_validate(order)

    order = await cancel_order(session, order, idempotency_key)
    return OrderOut.model_validate(order)
