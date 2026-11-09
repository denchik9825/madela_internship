import logging

from app.schemas.main import OrderOut
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.orders import Order

from sqlalchemy.exc import SQLAlchemyError
from fastapi import HTTPException, status
from sqlalchemy.orm import selectinload

log = logging.getLogger("ServiceOrder")

def get_order_service():
    return ServiceOrder()

class ServiceOrder:
    async def get_order_id(self, order_id : int, session: AsyncSession):
        try:
            res = await session.get(Order, order_id, options=[selectinload(Order.items)])
        except SQLAlchemyError:
            log.error("DB error при получении order %s", order_id, exc_info=True)
            raise
        if res is None:
            log.info(f"Заказ по данному ID: {order_id}, не найден")
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Заказ не найден")
        log.info(f"Получен order по Id {order_id}")
        return OrderOut.model_validate(res)
