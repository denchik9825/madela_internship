from typing import Annotated

from app.database.main import get_db
from app.models.inventory import Inventory
from app.broker.publisher import publish
from app.schemas.inventory import StockOut, ReserveIn, ReserveOut, ReserveCommit, ReserveCommitOut, ReleaseStockIn, ReleaseStockOut
from app.services.service import reservation_order, reservation_confirmed, reservation_cancel
from app.exceptions import ProductNotFound, InsufficientStock, CannotConfirm, CannotCancel

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import APIRouter, Depends, HTTPException


api_router = APIRouter()

@api_router.get("/stock/{product_id}", response_model=StockOut)
async def get_product_id(product_id: int, session:Annotated[AsyncSession, Depends(get_db)]):
    res = await session.scalar(select(Inventory).where(Inventory.product_id == product_id))
    if res is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return StockOut.model_validate(res)

@api_router.post("/stock/reserve", response_model=ReserveOut)
async def reserve_product(session:Annotated[AsyncSession, Depends(get_db)], payload: ReserveIn):
    data = {
        "order_id": payload.order_id,
        "items": [item.model_dump() for item in payload.order_items]
    }
    try:
        res, stock_changes = await reservation_order(data, session)
    except ProductNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InsufficientStock as e:
        raise HTTPException(status_code=409, detail=str(e))
    await session.commit()
    await publish("inventory.changes_stock", stock_changes)
    return ReserveOut.model_validate(res)

@api_router.post("/stock/commit", response_model=ReserveCommitOut)
async def stock_commit(session:Annotated[AsyncSession, Depends(get_db)], payload: ReserveCommit):
    data  = payload.model_dump()
    try:
        res = await reservation_confirmed(data, session)
    except CannotConfirm as e:
        raise HTTPException(status_code=409, detail=str(e))
    await session.commit()
    return ReserveCommitOut.model_validate(res)

@api_router.post("/stock/release")
async def release_stock(session:Annotated[AsyncSession, Depends(get_db)], payload:ReleaseStockIn):
    data = payload.model_dump()
    try:
        res, stock_changes = await reservation_cancel(data, session)
    except ProductNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except CannotCancel as e:
        raise HTTPException(status_code=409, detail=str(e))
    await session.commit()
    await publish("inventory.changes_stock", stock_changes)
    return ReleaseStockOut.model_validate(res)