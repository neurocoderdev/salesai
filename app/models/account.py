"""Account model — the single identity entity (account == user).

A person signs up as one Account. `role` is either "admin" (super-admin, sees
every account's data) or "user" (scoped to their own account). Authentication
matches the JWT subject against this table.
"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.constant import SCOPE_USER
from app.framework.model import BaseModel


class Account(BaseModel):
    __tablename__ = "accounts"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password: Mapped[str] = mapped_column(String(255))
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(16), default=SCOPE_USER)
    is_active: Mapped[bool] = mapped_column(default=True)
