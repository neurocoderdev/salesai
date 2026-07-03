"""Base DTO (Pydantic v2).

A DTO defines the *writable* request shape and its validation rules for a
module. It intentionally does NOT declare the audit/system fields
(id, account_id, created_*, ...) — those are owned by the framework and set
from the requester, never accepted from the client.

Loose typing: `extra="allow"` lets clients send fields the DTO does not
declare; the repository routes any such extras into the model's JSONB `data`
column. Declared fields are validated strictly.

Search / catalogue metadata is declared with the class attributes
`search_fields` and `catalogue_fields` (the equivalents of the old
`@Searchable` / `@Catalogue` decorators). Call `register_dto(Dto, "ModelName")`
once when wiring the module so the registry is populated.
"""

from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict

from app.framework.registry import register_catalogue, register_searchables


class BaseDTO(BaseModel):
    model_config = ConfigDict(
        extra="allow",
        str_strip_whitespace=True,
        populate_by_name=True,
    )

    # Human label used in response messages; defaults to the class name.
    label: ClassVar[str | None] = None
    # Field names eligible for text search (ILIKE) and for catalogue projection.
    search_fields: ClassVar[list[str]] = []
    catalogue_fields: ClassVar[list[str]] = []

    def writable_dict(self, *, exclude_unset: bool = False) -> dict[str, Any]:
        """Return the validated fields as a plain dict for persistence.

        System fields are never present on a DTO, so everything here is
        client-writable.
        """
        return self.model_dump(exclude_unset=exclude_unset, mode="python")


def register_dto(dto_cls: type[BaseDTO], model_name: str) -> None:
    """Register a DTO's search/catalogue metadata against a model name."""
    if dto_cls.search_fields:
        register_searchables(model_name, dto_cls.search_fields)
    if dto_cls.catalogue_fields:
        register_catalogue(model_name, dto_cls.catalogue_fields)
