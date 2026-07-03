"""Query options for list/catalogue endpoints.

Parsed from the request query string into a validated Pydantic model. The
repository consumes it to build the SELECT (pagination, sort, search, select,
arbitrary field filters, and soft-delete/trash handling).

Mirrors `src/lib/listOptions.ts`.
"""

import json
import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

# escape user-supplied search text so it is treated literally in ILIKE
_ESCAPE_RE = re.compile(r"([%_\\])")


class ListOptions(BaseModel):
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=15, ge=1)
    search: str = ""
    sort: str = "created_at"
    sort_order: str = "desc"
    select: str = ""
    # arbitrary equality filters, e.g. {"status": 1}
    filter: dict[str, Any] = Field(default_factory=dict)
    trash: bool = False

    @field_validator("search")
    @classmethod
    def _clean_search(cls, v: str) -> str:
        v = (v or "").strip()
        return _ESCAPE_RE.sub(r"\\\1", v)

    @field_validator("sort_order")
    @classmethod
    def _norm_order(cls, v: str) -> str:
        return "desc" if str(v).lower() == "desc" else "asc"

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.limit

    @property
    def descending(self) -> bool:
        return self.sort_order == "desc"

    def select_fields(self) -> list[str]:
        return [f.strip() for f in self.select.split(",") if f.strip()]

    @classmethod
    def from_query(cls, query: dict[str, Any]) -> "ListOptions":
        data = dict(query)
        raw_filter = data.get("filter")
        if isinstance(raw_filter, str) and raw_filter:
            try:
                data["filter"] = json.loads(raw_filter)
            except (ValueError, TypeError):
                data["filter"] = {}
        # trash listing is disabled from the client (matches old behaviour)
        data["trash"] = False
        return cls.model_validate(data)
