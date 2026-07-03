"""Authentication dependency (the `authMiddleware` equivalent).

Flow:
  1. Extract the Bearer JWT from the Authorization header.
  2. Verify signature + expiry locally (no Redis).
  3. Match the token subject against the accounts table (JWT + DB matching).
  4. Build and attach a `Requester` carrying the resolved scope (role).

Attach `Depends(get_requester)` to any route that requires authentication.
Use `Depends(require_admin)` to additionally gate a route to admins.
"""

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constant import SCOPE_ADMIN
from app.db.session import get_session
from app.errors.http import UnauthenticatedError, UnauthorizedError
from app.lib.requester import Requester
from app.lib.security import decode_token
from app.messages import ErrorMessages
from app.models.account import Account


async def get_requester(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> Requester:
    bearer = request.headers.get("authorization")
    if not bearer:
        raise UnauthenticatedError()
    parts = bearer.split(" ")
    token = parts[1] if len(parts) == 2 else parts[0]
    if not token:
        raise UnauthenticatedError()

    payload = decode_token(token)
    if not payload:
        raise UnauthenticatedError(ErrorMessages.INVALID_TOKEN)

    account_id = payload.get("sub")
    account = (
        await session.execute(select(Account).where(Account.id == account_id))
    ).scalar_one_or_none()
    if account is None or not account.is_active or account.deleted_at is not None:
        raise UnauthenticatedError(ErrorMessages.ACCOUNT_INACTIVE)

    return Requester(
        id=account.id,
        email=account.email,
        scope=account.role,
        account_id=account.id,
        ip=request.client.host if request.client else None,
        ua=request.headers.get("user-agent"),
        jwt=token,
    )


async def require_admin(requester: Requester = Depends(get_requester)) -> Requester:
    if requester.scope != SCOPE_ADMIN:
        raise UnauthorizedError(ErrorMessages.ADMIN_REQUIRED)
    return requester
