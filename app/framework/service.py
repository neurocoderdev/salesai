"""Base service — business logic and orchestration.

Wraps the repository CRUD, raises `NotFoundError` when appropriate, and applies
the optional `private_fields` policy (stripping sensitive keys from results).
Kafka / Firehose / admin-log emission from the old stack has been removed.

Services return plain dicts (via the model's `to_dict()`), ready for the
response envelope.
"""

from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors.http import NotFoundError
from app.framework.model import BaseModel
from app.framework.repository import Repository
from app.lib.list_options import ListOptions
from app.lib.requester import Requester

M = TypeVar("M", bound=BaseModel)
R = TypeVar("R", bound=Repository)


@dataclass
class PrivateFields:
    """Strip sensitive keys from results.

    `fields`   : keys removed from every returned record.
    `expose_on`: method names where stripping is skipped (full record returned).
    """

    fields: list[str] = field(default_factory=list)
    expose_on: list[str] = field(default_factory=list)


@dataclass
class ServiceOptions:
    private_fields: PrivateFields | None = None


class Service(Generic[M, R]):
    def __init__(self, repository: R, options: ServiceOptions | None = None) -> None:
        self.repository = repository
        self.options = options or ServiceOptions()

    # ---- private-fields helpers -------------------------------------------

    def _strip(self, record: dict) -> dict:
        pf = self.options.private_fields
        if not pf or not pf.fields:
            return record
        for key in pf.fields:
            record.pop(key, None)
        return record

    def _apply_private_fields(self, method: str, result: Any, is_list: bool = False) -> Any:
        pf = self.options.private_fields
        if not pf or not pf.fields:
            return result
        if method in pf.expose_on:
            return result
        if is_list:
            for record in result.get("data", []):
                self._strip(record)
            return result
        return self._strip(result)

    @staticmethod
    def _to_dict(instance: BaseModel) -> dict:
        return instance.to_dict()

    # ---- CRUD --------------------------------------------------------------

    async def list(self, session: AsyncSession, opts: ListOptions, requester: Requester) -> dict:
        result = await self.repository.list(session, opts, requester)
        return self._apply_private_fields("list", result, is_list=True)

    async def catalogue(self, session: AsyncSession, opts: ListOptions, requester: Requester) -> dict:
        result = await self.repository.catalogue(session, opts, requester)
        return self._apply_private_fields("catalogue", result, is_list=True)

    async def create(self, session: AsyncSession, data: dict, requester: Requester) -> dict:
        instance = await self.repository.create(session, data, requester)
        return self._apply_private_fields("create", self._to_dict(instance))

    async def view(self, session: AsyncSession, id: str, requester: Requester) -> dict:
        instance = await self.repository.view(session, id, requester)
        if instance is None:
            raise NotFoundError()
        return self._apply_private_fields("view", self._to_dict(instance))

    async def update(self, session: AsyncSession, id: str, data: dict, requester: Requester) -> dict:
        instance = await self.repository.update(session, id, data, requester)
        if instance is None:
            raise NotFoundError()
        return self._apply_private_fields("update", self._to_dict(instance))

    async def delete(self, session: AsyncSession, id: str, requester: Requester) -> dict:
        instance = await self.repository.delete(session, id, requester)
        if instance is None:
            raise NotFoundError()
        return self._apply_private_fields("delete", self._to_dict(instance))

    async def destroy(self, session: AsyncSession, id: str, requester: Requester) -> dict:
        instance = await self.repository.destroy(session, id, requester)
        if instance is None:
            raise NotFoundError()
        return self._apply_private_fields("destroy", self._to_dict(instance))

    async def restore(self, session: AsyncSession, id: str, requester: Requester) -> dict:
        instance = await self.repository.restore(session, id, requester)
        if instance is None:
            raise NotFoundError()
        return self._apply_private_fields("restore", self._to_dict(instance))
