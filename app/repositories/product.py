"""Product repository.

Extends the base CRUD with a custom `update_status` query. Add further custom
queries here when the inherited base CRUD is insufficient.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.framework import Repository, utcnow
from app.lib.requester import Requester
from app.models.product import Product


class ProductRepository(Repository[Product]):
    def __init__(self) -> None:
        super().__init__(Product)

    async def update_status(
        self, session: AsyncSession, id: str, status: int, requester: Requester
    ) -> Product | None:
        instance = await self.view(session, id, requester)
        if instance is None:
            return None
        instance.status = status
        merged = dict(getattr(instance, "data", {}) or {})
        merged.update(
            {"status_changed_at": utcnow().isoformat(), "status_changed_by": requester.id}
        )
        instance.data = merged
        instance.updated_at = utcnow()
        instance.updated_by = requester.id
        await session.flush()
        await session.refresh(instance)
        return instance


product_repository = ProductRepository()
