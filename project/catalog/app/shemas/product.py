from typing import Optional, List

from pydantic import BaseModel, Field, ConfigDict


class ProductBase(BaseModel):
    name: str = Field(..., max_length=50, description="Название товара")
    description: str = Field(..., max_length=500, description="Описание товара")
    price: float = Field(..., ge=0.0, description="Цена товара")
    seller: str = Field(..., max_length=50, description="Продавец")
    stock: int = Field(..., ge=0)

class ProductCreate(ProductBase):
    pass

class ProductOut(ProductBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

class ProductAllOut(BaseModel):
    page: int
    size: int
    total: int
    products: List[ProductOut]

class ProductUpdate(BaseModel):
    name:Optional[str] = None
    description: Optional[str] = None
    price:Optional[float] = None
    seller: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)