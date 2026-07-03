"""Base repository — all database access for a module flows through here.

Provides the standard CRUD surface (list, catalogue, view, create, update,
delete, destroy, restore) against PostgreSQL via async SQLAlchemy, including:

  - scope-based row filtering (admin = all, user = own account)
  - text search (ILIKE) over registered searchable fields
  - arbitrary equality filters
  - sort + offset pagination
  - soft delete / restore / hard destroy

Loose fields: any DTO field that is not a real column on the model is stored
in the model's JSONB `data` column. Search / sort / filter transparently reach
into `data` for such fields.

No business logic lives here — repositories only compose queries.
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constant import SCOPE_USER
from app.framework.model import BaseModel, utcnow
from app.framework.registry import get_catalogue_fields, get_searchables
from app.lib.list_options import ListOptions
from app.lib.requester import Requester

M = TypeVar("M", bound=BaseModel)


class Repository(Generic[M]):
    def __init__(self, model: type[M]) -> None:
        self.model = model
        # model name used for searchable/catalogue registry lookups
        self.model_name = model.__name__

    # ---- helpers -----------------------------------------------------------

    def _is_column(self, field: str) -> bool:
        return field in self.model.column_names()

    def _search_expr(self, field: str):
        """Text expression for ILIKE search — reaches into JSONB as text when
        the field is not a real column. Portable across JSON/JSONB."""
        if self._is_column(field):
            return getattr(self.model, field)
        return self.model.data[field].as_string()

    def _sort_expr(self, field: str):
        """Sort expression. Real columns sort by their native type; loose JSONB
        fields sort as text (portable default)."""
        if self._is_column(field):
            return getattr(self.model, field)
        return self.model.data[field].as_string()

    def _filter_expr(self, field: str, value: Any):
        """Equality expression for a filter. For loose JSONB fields the JSON
        element is compared using an accessor chosen by the value's type, so
        `{"tier": 5}` matches a numeric JSON value rather than failing a
        text-vs-int comparison. Portable across JSON/JSONB."""
        if self._is_column(field):
            return getattr(self.model, field) == value
        element = self.model.data[field]
        if isinstance(value, bool):
            return element.as_boolean() == value
        if isinstance(value, int):
            return element.as_integer() == value
        if isinstance(value, float):
            return element.as_float() == value
        return element.as_string() == (None if value is None else str(value))

    def _scope_filter(self, requester: Requester) -> list[ColumnElement[bool]]:
        """Row-level scope. admin -> unrestricted; user -> own account only."""
        if requester.scope == SCOPE_USER:
            return [self.model.account_id == requester.account_id]
        return []

    def _split_fields(self, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        """Partition a payload into (real-column values, loose data values)."""
        cols = self.model.column_names()
        own: dict[str, Any] = {}
        extra: dict[str, Any] = {}
        for key, value in payload.items():
            if key in cols:
                own[key] = value
            else:
                extra[key] = value
        return own, extra

    # ---- read --------------------------------------------------------------

    async def list(self, session: AsyncSession, opts: ListOptions, requester: Requester) -> dict:
        conditions: list[ColumnElement[bool]] = []

        # soft-delete / trash
        if opts.trash:
            conditions.append(self.model.deleted_at.is_not(None))
        else:
            conditions.append(self.model.deleted_at.is_(None))

        # scope
        conditions.extend(self._scope_filter(requester))

        # search over registered searchable fields
        searchables = get_searchables(self.model_name)
        if opts.search and searchables:
            term = f"%{opts.search}%"
            conditions.append(or_(*[self._search_expr(f).ilike(term) for f in searchables]))

        # arbitrary equality filters
        for key, value in (opts.filter or {}).items():
            conditions.append(self._filter_expr(key, value))

        stmt = select(self.model).where(*conditions)

        # sort
        order_col = self._sort_expr(opts.sort)
        stmt = stmt.order_by(order_col.desc() if opts.descending else order_col.asc())

        # pagination
        stmt = stmt.offset(opts.offset).limit(opts.limit)

        rows = (await session.execute(stmt)).scalars().all()
        select_fields = opts.select_fields()
        data = [self._project(r.to_dict(), select_fields) for r in rows]

        info = {"page": opts.page, "limit": opts.limit, "select": opts.select}
        return {"data": data, "info": info}

    async def catalogue(self, session: AsyncSession, opts: ListOptions, requester: Requester) -> dict:
        opts.select = ",".join(get_catalogue_fields(self.model_name))
        opts.filter = {**(opts.filter or {}), "status": 1}
        return await self.list(session, opts, requester)

    @staticmethod
    def _project(record: dict, fields: list[str]) -> dict:
        if not fields:
            return record
        keep = set(fields) | {"id"}
        return {k: v for k, v in record.items() if k in keep}

    async def view(self, session: AsyncSession, id: str, requester: Requester) -> M | None:
        conditions = [self.model.id == id, self.model.deleted_at.is_(None)]
        conditions.extend(self._scope_filter(requester))
        return (await session.execute(select(self.model).where(*conditions))).scalar_one_or_none()

    # ---- write -------------------------------------------------------------

    async def create(self, session: AsyncSession, data: dict[str, Any], requester: Requester) -> M:
        own, extra = self._split_fields(data)
        instance = self.model(**own)
        # merge loose fields into JSONB data
        if extra:
            merged = dict(getattr(instance, "data", {}) or {})
            merged.update(extra)
            instance.data = merged
        # audit / ownership — never taken from the client
        instance.account_id = requester.account_id
        instance.created_by = requester.id
        instance.updated_by = requester.id
        instance.deleted_at = None
        instance.deleted_by = None
        session.add(instance)
        await session.flush()
        await session.refresh(instance)
        return instance

    async def update(
        self, session: AsyncSession, id: str, data: dict[str, Any], requester: Requester
    ) -> M | None:
        instance = await self.view(session, id, requester)
        if instance is None:
            return None
        # system fields are never client-writable
        for protected in ("id", "account_id", "created_at", "created_by",
                           "updated_at", "updated_by", "deleted_at", "deleted_by", "data"):
            data.pop(protected, None)
        own, extra = self._split_fields(data)
        for key, value in own.items():
            setattr(instance, key, value)
        if extra:
            # Loose (JSONB) fields follow JSON Merge Patch semantics: a value of
            # `null` REMOVES the key entirely; any other value sets/overwrites it.
            merged = dict(getattr(instance, "data", {}) or {})
            for key, value in extra.items():
                if value is None:
                    merged.pop(key, None)
                else:
                    merged[key] = value
            instance.data = merged
        instance.updated_at = utcnow()
        instance.updated_by = requester.id
        await session.flush()
        await session.refresh(instance)
        return instance

    async def delete(self, session: AsyncSession, id: str, requester: Requester) -> M | None:
        """Soft delete."""
        instance = await self.view(session, id, requester)
        if instance is None:
            return None
        instance.deleted_at = utcnow()
        instance.deleted_by = requester.id
        await session.flush()
        await session.refresh(instance)
        return instance

    async def destroy(self, session: AsyncSession, id: str, requester: Requester) -> M | None:
        """Hard delete."""
        instance = await self.view(session, id, requester)
        if instance is None:
            return None
        await session.delete(instance)
        await session.flush()
        return instance

    async def restore(self, session: AsyncSession, id: str, requester: Requester) -> M | None:
        conditions = [self.model.id == id, self.model.deleted_at.is_not(None)]
        conditions.extend(self._scope_filter(requester))
        instance = (
            await session.execute(select(self.model).where(*conditions))
        ).scalar_one_or_none()
        if instance is None:
            return None
        instance.deleted_at = None
        instance.deleted_by = None
        await session.flush()
        await session.refresh(instance)
        return instance
