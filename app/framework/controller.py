"""Base controller — parses input, validates the DTO, delegates, shapes output.

No business logic lives here. Each handler receives the already-resolved
`AsyncSession` and `Requester` (injected by the router via FastAPI
dependencies) plus the raw request data, validates against the module DTO, and
wraps the service result in the standard response envelope.

Validation errors from Pydantic are re-raised as `SchemaValidationError` so the
global handler renders them with the failing field path.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Generic, TypeVar

from pydantic import ValidationError, create_model
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors.http import SchemaValidationError
from app.framework.dto import BaseDTO
from app.framework.model import BaseModel
from app.framework.repository import Repository
from app.framework.service import Service
from app.lib.list_options import ListOptions
from app.lib.requester import Requester
from app.lib.response import ServerResponse, calculate_pagination
from app.messages import Messages

D = TypeVar("D", bound=BaseDTO)
S = TypeVar("S", bound=Service)


def _deep_trim(value: Any) -> Any:
    """Recursively strip whitespace from every string in a nested structure.

    Mirrors the original `trimStrings` behaviour: declared, loose, nested, and
    array string values are all trimmed (Pydantic's str_strip_whitespace only
    covers declared fields).
    """
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return {k: _deep_trim(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep_trim(v) for v in value]
    return value


def _to_schema_error(exc: ValidationError) -> SchemaValidationError:
    errors = [
        {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
        for e in exc.errors()
    ]
    return SchemaValidationError(errors)


@lru_cache(maxsize=None)
def _partial_model(dto_cls: type[BaseDTO]) -> type[BaseDTO]:
    """A cached all-optional twin of the DTO.

    Every declared field becomes optional (default None) while keeping its type
    and `Field(...)` constraints, so a partial update validates the fields that
    ARE present (constraints enforced) and skips those that are absent.
    """
    field_defs: dict[str, Any] = {}
    for name, info in dto_cls.model_fields.items():
        field_defs[name] = (info.annotation | None, None)
    # inherits extra="allow" + str_strip_whitespace from BaseDTO
    return create_model(
        f"{dto_cls.__name__}Partial",
        __base__=BaseDTO,
        __module__=dto_cls.__module__,
        **field_defs,
    )


class Controller(Generic[D, S]):
    def __init__(self, service: S, dto_cls: type[D]) -> None:
        self.service = service
        self.dto_cls = dto_cls

    def _label(self) -> str:
        return self.dto_cls.label or self.dto_cls.__name__

    # ---- validation --------------------------------------------------------

    def validate(self, data: Any, partial: bool = False) -> dict:
        """Validate `data` against the module DTO and return a plain dict.

        On create (`partial=False`) the full DTO is validated (required fields
        enforced, defaults applied). On update (`partial=True`) only the keys
        actually present in the body are validated — missing required fields are
        skipped, so a partial update never fails for absent fields and DTO
        defaults never overwrite existing values.
        """
        payload = _deep_trim(data if isinstance(data, dict) else {})
        try:
            if partial:
                return self._validate_partial(payload)
            instance = self.dto_cls.model_validate(payload)
            return instance.writable_dict()
        except ValidationError as exc:
            raise _to_schema_error(exc) from exc

    @staticmethod
    def validate_dto(dto_cls: type[BaseDTO], data: Any) -> BaseDTO:
        """Validate arbitrary data against a given DTO, raising the standard
        SchemaValidationError (→ 422) on failure. Use in custom handlers so they
        share the base controller's error shape instead of leaking a raw
        pydantic error (which would surface as a 500)."""
        payload = _deep_trim(data if isinstance(data, dict) else {})
        try:
            return dto_cls.model_validate(payload)
        except ValidationError as exc:
            raise _to_schema_error(exc) from exc

    def _validate_partial(self, payload: dict) -> dict:
        """Validate only the fields present in `payload`.

        Uses an all-optional twin of the DTO so absent required fields are
        skipped while present fields (declared or loose) are still validated
        and coerced. Only keys actually sent in the body are returned.
        """
        model = _partial_model(self.dto_cls)
        instance = model.model_validate(payload)
        body_keys = set(payload.keys())
        return {
            k: v
            for k, v in instance.writable_dict(exclude_unset=False).items()
            if k in body_keys
        }

    # ---- standard handlers -------------------------------------------------

    def _msg(self, template: str, **kwargs: str) -> str:
        return template.format(module=self._label(), **kwargs)

    async def list(self, session: AsyncSession, requester: Requester, query: dict) -> dict:
        opts = ListOptions.from_query(query)
        result = await self.service.list(session, opts, requester)
        pagination = calculate_pagination(opts.page, opts.limit, len(result["data"]))
        return ServerResponse.success(
            self._msg(Messages.LIST), result["data"], {"pagination": pagination}
        )

    async def catalogue(self, session: AsyncSession, requester: Requester, query: dict) -> dict:
        opts = ListOptions.from_query(query)
        result = await self.service.catalogue(session, opts, requester)
        pagination = calculate_pagination(opts.page, opts.limit, len(result["data"]))
        return ServerResponse.success(
            self._msg(Messages.CATALOGUE), result["data"], {"pagination": pagination}
        )

    async def create(self, session: AsyncSession, requester: Requester, body: dict) -> dict:
        data = self.validate(body, partial=False)
        result = await self.service.create(session, data, requester)
        return ServerResponse.success(self._msg(Messages.CREATED), result)

    async def view(self, session: AsyncSession, requester: Requester, id: str) -> dict:
        result = await self.service.view(session, id, requester)
        return ServerResponse.success(self._msg(Messages.FETCHED), result)

    async def update(self, session: AsyncSession, requester: Requester, id: str, body: dict) -> dict:
        data = self.validate(body, partial=True)
        result = await self.service.update(session, id, data, requester)
        return ServerResponse.success(self._msg(Messages.UPDATED), result)

    async def delete(self, session: AsyncSession, requester: Requester, id: str) -> dict:
        result = await self.service.delete(session, id, requester)
        return ServerResponse.success(self._msg(Messages.DELETED), result)

    async def destroy(self, session: AsyncSession, requester: Requester, id: str) -> dict:
        result = await self.service.destroy(session, id, requester)
        return ServerResponse.success(self._msg(Messages.DESTROYED), result)

    async def restore(self, session: AsyncSession, requester: Requester, id: str) -> dict:
        result = await self.service.restore(session, id, requester)
        return ServerResponse.success(self._msg(Messages.RESTORED), result)
