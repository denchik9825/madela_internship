from datetime import datetime
from decimal import Decimal

from app.database.main import Base
from sqlalchemy import Integer, String, Numeric, ForeignKey, CheckConstraint, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column,relationship


class Inventory(Base):
    __tablename__ = 'inventory'
    id:Mapped[int] = mapped_column(primary_key=True)
    product_id:Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    name:Mapped[str] = mapped_column(String(150), nullable=False)
    stock:Mapped[int] = mapped_column(Integer, nullable=False)
    price:Mapped[Decimal] = mapped_column(Numeric(12,2), nullable=False)
    __table_args__ = (
        CheckConstraint('stock >= 0', name='ck_inventory_stock_non_negative'),
        CheckConstraint('price >= 0', name='ck_inventory_price_non_negative'),
    )

class ReservationItems(Base):
    __tablename__ = 'reservationItems'
    id:Mapped[int] = mapped_column(primary_key=True)
    reservation_id:Mapped[int] = mapped_column(ForeignKey('reservations.id'), nullable=False)
    product_id:Mapped[int] = mapped_column(Integer, nullable=False)
    name:Mapped[str] = mapped_column(String(150), nullable=False)
    price:Mapped[Decimal] = mapped_column(Numeric(12,2), nullable=False)
    qty:Mapped[int] = mapped_column(Integer, nullable=False)
    reservation:Mapped["Reservation"] = relationship(back_populates="order_items")

    __table_args__ = (
        CheckConstraint('qty > 0', name='ck_reservation_items_qty_positive'),
        CheckConstraint('price >= 0', name='ck_reservation_items_price_non_negative'),
    )

class Reservation(Base):
    __tablename__ = 'reservations'
    id:Mapped[int] = mapped_column(primary_key=True)
    order_id:Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    status:Mapped[str] = mapped_column(String(50), nullable=False)
    total:Mapped[Decimal] = mapped_column(Numeric(12,2), nullable=False)
    created_at:Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    order_items:Mapped[list["ReservationItems"]] = relationship(back_populates="reservation", cascade="all, delete-orphan", lazy="selectin")