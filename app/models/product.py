"""Product model.

Declare real, indexable columns here. Extra loose fields sent by the client are
stored in the inherited JSONB `data` column. Keep the schema lean.
"""

from sqlalchemy import Boolean, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.framework.model import BaseModel


class Product(BaseModel):
    __tablename__ = "products"

    name: Mapped[str] = mapped_column(String(255), index=True)
    sku: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    price: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    availability: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    category: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    status: Mapped[int] = mapped_column(Integer, default=1, index=True)
    # anything not declared above is stored loosely in the JSONB `data` column
