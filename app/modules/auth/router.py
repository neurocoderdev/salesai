"""Auth routes: register + login.

These are public (no auth dependency). Login matches credentials against the
accounts table and returns a JWT the frontend stores directly.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constant import SCOPE_USER
from app.db.session import get_session
from app.errors.http import BadRequestError, UnauthenticatedError
from app.lib.response import ServerResponse
from app.lib.security import hash_password, sign_token, verify_password
from app.messages import ErrorMessages, Messages
from app.models.account import Account

router = APIRouter()


class RegisterBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: str | None = None


class LoginBody(BaseModel):
    email: EmailStr
    password: str


@router.post("/register")
async def register(body: RegisterBody, session: AsyncSession = Depends(get_session)):
    exists = (
        await session.execute(select(Account).where(Account.email == body.email))
    ).scalar_one_or_none()
    if exists is not None:
        raise BadRequestError(ErrorMessages.EMAIL_EXISTS)

    account = Account(
        email=body.email,
        password=hash_password(body.password),
        name=body.name,
        role=SCOPE_USER,
    )
    # self-owned: account is its own account
    session.add(account)
    await session.flush()
    account.account_id = account.id
    account.created_by = account.id
    account.updated_by = account.id
    await session.flush()

    token = sign_token(account_id=account.id, email=account.email, role=account.role)
    return ServerResponse.success(
        Messages.REGISTERED,
        {"token": token, "account": {"id": account.id, "email": account.email, "role": account.role}},
    )


@router.post("/login")
async def login(body: LoginBody, session: AsyncSession = Depends(get_session)):
    account = (
        await session.execute(select(Account).where(Account.email == body.email))
    ).scalar_one_or_none()
    if account is None or not verify_password(body.password, account.password):
        raise UnauthenticatedError(ErrorMessages.INVALID_CREDENTIALS)
    if not account.is_active or account.deleted_at is not None:
        raise UnauthenticatedError(ErrorMessages.ACCOUNT_DISABLED)

    token = sign_token(account_id=account.id, email=account.email, role=account.role)
    return ServerResponse.success(
        Messages.LOGIN_SUCCESS,
        {"token": token, "account": {"id": account.id, "email": account.email, "role": account.role}},
    )
