"""The authenticated caller, resolved by the auth dependency from the JWT + DB.

Since Account and User are the same entity, `account_id` == `id`. The
repository layer uses `scope` to decide row-level filtering:
  - admin -> no filter (super-admin, sees all accounts)
  - user  -> scoped to their own account_id
"""

from dataclasses import dataclass

from app.constant import SCOPE_ADMIN


@dataclass(slots=True)
class Requester:
    id: str
    email: str
    scope: str  # "admin" | "user"
    account_id: str
    ip: str | None = None
    ua: str | None = None
    jwt: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.scope == SCOPE_ADMIN
