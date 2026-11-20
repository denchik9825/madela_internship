from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


from app.exceptions import CannotCancel, CannotConfirm, InsufficientStock, ProductNotFound
from app.models.inventory import Inventory, Reservation, ReservationItems



def _serialize(inv: Inventory) -> dict:
    return {"inv_id":inv.id, "product_id": inv.product_id, "name": inv.name, "stock": inv.stock, "price": str(inv.price)}

async def add_inventory_product(payload:dict, session: AsyncSession):
    existing = await session.scalar(select(Inventory).where(Inventory.product_id == payload['product_id']))
    if existing:
        return _serialize(existing)
    inventory = Inventory(product_id =payload['product_id'], name=payload['name'], stock=payload['stock'], price=payload['price'])
    session.add(inventory)
    await session.flush()
    return _serialize(inventory)

async def update_inventory_product(payload:dict, session: AsyncSession):
    product_id = payload.get('product_id')
    if product_id is None:
        raise ValueError("Catalog update without product_id")
    inventory = await session.scalar(select(Inventory).where(Inventory.product_id == payload['product_id']))
    if inventory is None:
        raise ProductNotFound(product_id=payload['product_id'])
    if "name" in payload:
        inventory.name = payload['name']
    if "price" in payload:
        inventory.price = payload['price']
    await session.flush()
    return _serialize(inventory)

async def get_reservation_by_order_id(order_id:int, session: AsyncSession):
    res = await session.scalar(select(Reservation).where(Reservation.order_id == order_id))
    return res

async def reservation_order(payload: dict, session: AsyncSession):
    items = sorted(payload["items"], key=lambda i: i["product_id"])
    reserv = Reservation(order_id=payload["order_id"], status="reserved",
                         total=Decimal("0"), order_items=[])
    session.add(reserv)
    total = Decimal("0")
    stock_changes: dict[int, int] = {}

    for item in items:
        inventory = await session.scalar(
            select(Inventory)
            .where(Inventory.product_id == item["product_id"])
            .with_for_update()
        )
        if inventory is None:
            raise ProductNotFound(product_id=item["product_id"])
        if inventory.stock < item["qty"]:
            raise InsufficientStock(order_id=reserv.order_id,
                                    product_id=item["product_id"],
                                    requested=item["qty"],
                                    available=inventory.stock)
        inventory.stock -= item["qty"]
        total += inventory.price * item["qty"]
        reserv.order_items.append(ReservationItems(
            product_id=inventory.product_id,
            name=inventory.name,
            price=inventory.price,
            qty=item["qty"],
        ))
        stock_changes[inventory.product_id] = inventory.stock

    reserv.total = total
    await session.flush()

    result = {
        "reservation_id": reserv.id,
        "order_id": reserv.order_id,
        "total": str(reserv.total),
        "order_items": [
            {"product_id": item.product_id, "name": item.name,
             "price": str(item.price), "qty": item.qty}
            for item in reserv.order_items
        ],
    }
    stock_event = {
        "items": [
            {"product_id": product_id, "stock": stock}
            for product_id, stock in stock_changes.items()
        ]
    }
    return result, stock_event

async def reservation_cancel(payload: dict, session: AsyncSession):
    reservation_id = payload.get("reservation_id")
    if reservation_id is None:
        raise CannotCancel(order_id=payload.get("order_id"),
                           reason="Inventory reservation without reservation_id")
    reservation = await session.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
    )
    if reservation is None:
        raise CannotCancel(order_id=payload.get("order_id"),
                           reason="Reservation not found.")
    result = {"reservation_id": reservation.id, "order_id": reservation.order_id,
              "status": reservation.status}

    if reservation.status in ("released", "returned"):
        return result, {"items": []}
    if reservation.status not in ("reserved", "committed"):
        raise CannotCancel(order_id=payload.get("order_id"),
                           reason=f"unexpected reservation status {reservation.status}")

    # committed означает, что товар уже списан после оплаты:
    # отмена такого заказа — это возврат товара на склад, а не снятие резерва.
    was_committed = reservation.status == "committed"

    stock_changes: dict[int, int] = {}
    for item in reservation.order_items:
        inventory = await session.scalar(
            select(Inventory)
            .where(Inventory.product_id == item.product_id)
            .with_for_update()
        )
        if inventory is None:
            raise ProductNotFound(product_id=item.product_id)
        inventory.stock += item.qty
        stock_changes[inventory.product_id] = inventory.stock

    reservation.status = "returned" if was_committed else "released"
    reservation.total = Decimal("0")
    await session.flush()

    result["status"] = reservation.status
    stock_event = {
        "items": [
            {"product_id": product_id, "stock": stock}
            for product_id, stock in stock_changes.items()
        ]
    }
    return result, stock_event

async def reservation_confirmed(payload: dict, session: AsyncSession):
    reservation_id = payload.get("reservation_id")
    order_id = payload.get("order_id")
    if reservation_id is None:
        raise CannotConfirm(order_id=order_id, reason="Inventory confirmed without reservation_id")
    reservation = await session.scalar(select(Reservation).where(Reservation.id == reservation_id).with_for_update())
    if reservation is None:
        raise CannotConfirm(order_id=order_id, reason="reservation not found")
    if reservation.status == "committed":
        return {"order_id": reservation.order_id, "reservation_id": reservation.id, "status":reservation.status}
    if reservation.status == "released":
        raise CannotConfirm(order_id=order_id, reason="Reservation don't confirmed, with reservation cancelled.")
    if reservation.status != "reserved":
        raise CannotConfirm(order_id=order_id, reason=f"unexpected status {reservation.status}")
    reservation.status = "committed"
    await session.flush()
    return {"order_id": reservation.order_id, "reservation_id": reservation.id, "status":reservation.status}

