from decimal import Decimal

from sqlalchemy import String, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from app.database.main import Base




class ProductSQL(Base):
    __tablename__ = "product"

    id:Mapped[int] = mapped_column(Integer, primary_key=True)
    name:Mapped[str] = mapped_column(String(50), nullable=False)
    description:Mapped[str] = mapped_column(String(500), nullable=False)
    price:Mapped[Decimal] = mapped_column(Numeric(12,2),default=0.0, nullable=False)
    seller:Mapped[str] = mapped_column(String(50),nullable=False)
    stock:Mapped[int] = mapped_column(Integer,default=0, nullable=False)

