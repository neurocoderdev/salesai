"""Base ORM model.

Every module model inherits from `BaseModel`, which provides:

  - `id`          : UUID primary key (opaque string ids, like Mongo ObjectId)
  - `account_id`  : owning account (== user id, since account and user are one)
  - audit columns : created_at/by, updated_at/by
  - soft delete   : deleted_at/by (soft delete is the default)
  - `data`        : JSONB column for loose / schema-less extra fields

Module-specific fields may be declared as real typed columns on the subclass
(preferred, indexable) OR simply carried inside `data` (loose typing). The
repository knows how to route DTO fields to whichever exists.

A JSON-portable variant of `data` (`JSON_VARIANT`) is used so the same models
run on PostgreSQL (JSONB) and on SQLite (JSON) for local/test runs.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.session import Base

# JSONB on Postgres, plain JSON elsewhere (SQLite for local/test).
JSON_VARIANT = JSON().with_variant(JSONB(), "postgresql")


def _uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BaseModel(Base):
    __abstract__ = True

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)

    # owning account (== user id). Populated from the requester on create.
    account_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)

    # loose / schema-less extra fields
    data: Mapped[dict] = mapped_column(JSON_VARIANT, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    updated_by: Mapped[str | None] = mapped_column(String(36), nullable=True)

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    deleted_by: Mapped[str | None] = mapped_column(String(36), nullable=True)

    # column names that live directly on the table (not inside `data`).
    # Computed lazily per class and cached.
    _own_columns: set[str] | None = None

    @classmethod
    def column_names(cls) -> set[str]:
        if cls._own_columns is None:
            cls._own_columns = {c.name for c in cls.__table__.columns}
        return cls._own_columns

    def to_dict(self) -> dict:
        """Flatten the record to a plain dict.

        Real columns are emitted at the top level; the contents of `data` are
        merged in alongside them so loose fields look like first-class fields
        to the caller (the schema-less feel of the old Mongo documents).
        """
        out: dict = {}
        for col in self.__table__.columns:
            if col.name == "data":
                continue
            val = getattr(self, col.name)
            if isinstance(val, datetime):
                val = val.isoformat()
            out[col.name] = val
        extras = getattr(self, "data", None) or {}
        for k, v in extras.items():
            out.setdefault(k, v)
        return out
