"""Standard response envelope: {success, message, data, meta, error}.

Every endpoint returns via `ServerResponse.success(...)` or
`ServerResponse.error(...)`. Never return raw data outside this envelope.
Mirrors `src/lib/response.ts`.
"""

from typing import Any

from app.constant import PAGINATION_MAX_LIMIT


def calculate_pagination(page: int = 1, limit: int = 15, count: int = 0) -> dict[str, Any]:
    capped = min(limit, PAGINATION_MAX_LIMIT)
    frm = (page - 1) * capped
    return {
        "per_page": capped,
        "page": page,
        "from": frm,
        "to": frm + count,
        "type": "offset",
    }


class ServerResponse:
    @staticmethod
    def success(
        message: str, data: Any = None, meta: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        return {
            "success": True,
            "message": message,
            "data": data,
            "meta": meta or {},
            "error": None,
        }

    @staticmethod
    def error(
        message: str, error: Any = None, meta: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        return {
            "success": False,
            "message": message,
            "data": None,
            "meta": meta or {},
            "error": error,
        }
