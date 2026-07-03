"""Product service.

Extends base CRUD with a custom `status` method. All domain logic and
orchestration lives at this layer — never in the controller or repository.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors.http import NotFoundError
from app.framework import Service
from app.lib.requester import Requester
from app.models.product import Product
from app.repositories.product import ProductRepository, product_repository


class ProductService(Service[Product, ProductRepository]):
    async def status(
        self, session: AsyncSession, id: str, status: int, requester: Requester
    ) -> dict:
        instance = await self.repository.update_status(session, id, status, requester)
        if instance is None:
            raise NotFoundError()
        return self._apply_private_fields("status", self._to_dict(instance))


product_service = ProductService(product_repository)
