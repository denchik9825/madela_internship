import json
import logging
import os
from typing import Iterable

from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from app.broker.publisher import publish
from app.shemas.product import ProductOut, ProductCreate, ProductUpdate
from app.models.product import ProductSQL
from app.redis_client import redis
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

log = logging.getLogger(__name__)


async def invalidate_cache(product_ids: Iterable[int]) -> None:
    keys = [f"products:id:{product_id}" for product_id in product_ids]
    if keys:
        await redis.delete(*keys)
    async for key in redis.scan_iter(match="products:page:*"):
        await redis.delete(key)


class ProductService:
    def __init__(self, session:AsyncSession):
        self.session = session

    async def get_all_products(self, page:int, size:int):
        key = f"products:page:{page}:size:{size}"

        cached = await redis.get(key)
        if cached is not None:
            return json.loads(cached)

        offset = (page-1)*size
        total = await self.session.execute(select(func.count()).select_from(ProductSQL))
        total = total.scalar_one()
        res = await self.session.execute(select(ProductSQL).offset(offset).limit(size))
        rows = res.scalars().all()
        result = {
            "page":page,
            "size":size,
            "total":total,
            "products":[ProductOut.model_validate(row).model_dump(mode="json") for row in rows]
        }
        await redis.set(key, json.dumps(result), ex= int(os.environ['REDIS_TTL']))
        return result

    async def get_product_by_id(self, product_id:int):
        key = f"products:id:{product_id}"
        cached = await redis.get(key)
        if cached is not None:
            return json.loads(cached)

        res = await self.session.execute(select(ProductSQL).where(ProductSQL.id == product_id))
        result = res.scalar_one_or_none()
        if result is None:
            return None
        data = ProductOut.model_validate(result).model_dump(mode="json")
        await redis.set(key, json.dumps(data), ex= int(os.environ['REDIS_TTL']))
        return data

    async def create_product(self, payload:ProductCreate):
        product = ProductSQL(**payload.model_dump())
        try:
            self.session.add(product)
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise HTTPException(status_code=409, detail="Product already exists!")
        await invalidate_cache([product.id])
        event_payload = {"product_id": product.id, "name": product.name,
                         "stock": product.stock, "price": str(product.price)}
        try:
            await publish(routing_key="catalog.created", payload=event_payload)
        except Exception:
            log.exception("Failed to publish catalog.created for product %s", product.id)
        return ProductOut.model_validate(product).model_dump(mode="json")

    async def update_product(self, payload:ProductUpdate, product_id:int):
        product = await self.session.get(ProductSQL, product_id)
        if product is None:
            raise HTTPException(status_code=404, detail="Product not found!")
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)
        if not changes:
            return ProductOut.model_validate(product).model_dump(mode="json")

        for key, value in changes.items():
            setattr(product, key, value)

        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            raise HTTPException(status_code=409, detail="Product already exists!")
        await invalidate_cache([product_id])
        event_payload = {"product_id": product.id, "name": product.name,
                         "price": str(product.price)}
        try:
            await publish(routing_key="catalog.updated", payload=event_payload)
        except Exception:
            log.exception("Failed to publish catalog.updated for product %s", product.id)
        return ProductOut.model_validate(product).model_dump(mode="json")
