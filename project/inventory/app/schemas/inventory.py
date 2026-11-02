from decimal import Decimal

from pydantic import BaseModel, Field, ConfigDict


class StockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int = Field(...)
    name: str = Field()
    price: Decimal = Field(..., ge=0)
    stock:int = Field(...)

class ResItemIn(BaseModel):
    product_id: int = Field(...)
    qty: int = Field(..., ge=1)

class ReserveIn(BaseModel):
    order_id: int = Field(...)
    order_items:list[ResItemIn] = Field(..., min_length=1)

class ReserveItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int = Field(...)
    name: str = Field(..., max_length=150)
    price: Decimal = Field(..., ge=0)
    qty: int = Field(..., ge=1)

class ReserveOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reservation_id: int = Field(...)
    order_id: int = Field(...)
    total: Decimal = Field(..., ge=0)
    order_items:list[ReserveItemOut] = Field(..., min_length=1)

class ReserveCommit(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reservation_id: int = Field(...)
    order_id: int = Field(...)

class ReserveCommitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reservation_id: int = Field(...)
    order_id: int = Field(...)
    status: str = Field(...)

class ReleaseStockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reservation_id: int = Field(...)
    order_id: int = Field(...)
    status: str = Field(...)

class ReleaseStockIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reservation_id: int = Field(...)
    order_id: int = Field(...)