import json
import logging
from json import JSONDecodeError

from sqlalchemy import select

from app.database.main import async_session
from app.models.product import ProductSQL
from app.services.product_service import invalidate_cache

log = logging.getLogger(__name__)


async def _apply_stock_changes(items: list[dict]) -> None:
    updates: dict[int, int] = {}
    for item in items:
        if not isinstance(item, dict):
            log.warning("inventory.changes_stock: skip bad item %r", item)
            continue
        try:
            product_id = int(item["product_id"])
            stock = int(item["stock"])
        except (KeyError, TypeError, ValueError):
            log.warning("inventory.changes_stock: skip bad item %r", item)
            continue
        updates[product_id] = stock

    if not updates:
        return

    async with async_session() as session:
        products = (await session.scalars(
            select(ProductSQL).where(ProductSQL.id.in_(updates))
        )).all()
        found = set()
        for product in products:
            product.stock = updates[product.id]
            found.add(product.id)
        await session.commit()

    missing = set(updates) - found
    if missing:
        log.warning("inventory.changes_stock: products not found: %s", sorted(missing))

    await invalidate_cache(updates)
    log.info("inventory.changes_stock: updated %s product(s)", len(found))


async def on_catalog_inventory(message):
    async with message.process(requeue=True):
        rk = message.routing_key or ""
        try:
            data = json.loads(message.body)
        except (JSONDecodeError, UnicodeDecodeError) as e:
            log.warning("Error decoding message rk=%s: %s", rk, e)
            return

        if not isinstance(data, dict):
            log.warning("Unexpected payload type rk=%s body=%r", rk, data)
            return

        if rk == "inventory.created":
            inv_id = data.get("inv_id")
            product_id = data.get("product_id")
            if inv_id is None or product_id is None:
                log.warning("inventory.created: bad payload rk=%s body=%r", rk, data)
                return
            log.info("Inventory created: inv=%s, product_id=%s", inv_id, product_id)
        elif rk == "inventory.updated":
            inv_id = data.get("inv_id")
            product_id = data.get("product_id")
            if inv_id is None or product_id is None:
                log.warning("inventory.updated: bad payload rk=%s body=%r", rk, data)
                return
            log.info("Inventory updated: inv=%s, product_id=%s", inv_id, product_id)
        elif rk == "inventory.changes_stock":
            items = data.get("items")
            if not isinstance(items, list):
                log.warning("inventory.changes_stock: bad payload body=%r", data)
                return
            if not items:
                return
            await _apply_stock_changes(items)
        else:
            log.warning("routing key %s not recognized", rk)
