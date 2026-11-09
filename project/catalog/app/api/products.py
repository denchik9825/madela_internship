from app.database.main import get_db
from app.services.product_service import ProductService
from app.shemas.product import ProductAllOut, ProductOut, ProductCreate, ProductUpdate
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import APIRouter, Query, Depends, HTTPException, status
from typing import Annotated

api_router = APIRouter()

@api_router.get("/health")
async def health():
    return {"status": "ok"}

@api_router.get("/products", response_model=ProductAllOut)
async def get_products(session: Annotated[AsyncSession, Depends(get_db)], page:Annotated[int, Query(ge=1)]=1, size:Annotated[int, Query(ge=1, le=100)]=20 ):
    return  await ProductService(session).get_all_products(page, size)

@api_router.get("/products/{product_id}", response_model=ProductOut)
async def get_product_by_id(product_id: int, session: Annotated[AsyncSession, Depends(get_db)]) -> ProductOut:
    product = await ProductService(session).get_product_by_id(product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product

@api_router.post("/products", response_model=ProductOut, status_code=201)
async def create_product(payload:ProductCreate, session: Annotated[AsyncSession, Depends(get_db)]):
    return await ProductService(session).create_product(payload)

@api_router.put("/products/{product_id}", response_model=ProductOut)
async def update_product(product_id:int, payload:ProductUpdate, session: Annotated[AsyncSession, Depends(get_db)]):
    return await ProductService(session).update_product(payload, product_id)