import logging
import uuid

from app.schemas.main import OrderOut
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.orders import Order

from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException, status
from sqlalchemy.orm import selectinload

log = logging.getLogger("ServiceOrder")

def get_order_service():
    return ServiceOrder()

class ServiceOrder:
    async def get_order_id(
        self,
        order_id: int,
        session: AsyncSession,
        requester: uuid.UUID,
    ):
        try:
            res = await session.scalar(
                select(Order)
                .where(Order.id == order_id, Order.user_id == requester)
                .options(selectinload(Order.items))
            )
        except SQLAlchemyError:
            log.error("DB error при получении order %s", order_id, exc_info=True)
            raise
        if res is None:
            # и «нет такого», и «чужой» — одинаковый ответ
            log.info("Заказ %s не найден для пользователя %s", order_id, requester)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Заказ не найден",
            )
        log.info(f"Получен order по Id {order_id}")
        return OrderOut.model_validate(res)
