"""Product DTO — request shape + validation.

`search_fields` / `catalogue_fields` replace the old @Searchable / @Catalogue
decorators. Extra fields not declared here are still accepted (loose typing)
and land in the model's JSONB `data` column.
"""

from decimal import Decimal
from enum import IntEnum
from typing import ClassVar

from pydantic import Field

from app.framework import BaseDTO, register_dto


class ProductStatus(IntEnum):
    INACTIVE = 0
    ACTIVE = 1
    DRAFT = 2
    PENDING = 3
    LOCKED = 4

    @classmethod
    def action(cls, status: int) -> str:
        return {
            0: "deactivated",
            1: "activated",
            2: "saved as draft",
            3: "saved as pending",
            4: "locked",
        }.get(status, "status changed")


class ProductDTO(BaseDTO):
    label: ClassVar[str] = "Product"
    search_fields: ClassVar[list[str]] = ["name", "sku", "category"]
    catalogue_fields: ClassVar[list[str]] = ["name", "price", "currency"]

    name: str = Field(min_length=1, max_length=255)
    sku: str | None = Field(default=None, max_length=64)
    price: Decimal = Field(default=Decimal("0"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    availability: bool = True
    stock: int = Field(default=0, ge=0)
    category: str | None = Field(default=None, max_length=120)
    status: ProductStatus = ProductStatus.ACTIVE
    # extra/undeclared fields sent by the client are stored in JSONB `data`


class ProductStatusDTO(BaseDTO):
    status: ProductStatus


register_dto(ProductDTO, "Product")
