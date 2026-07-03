"""Product router — maps HTTP verbs/paths to controller handlers.

Every route depends on `get_requester` (authentication). Append non-standard
endpoints below the generated CRUD set.
"""

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.controllers.product import product_controller
from app.db.session import get_session
from app.lib.requester import Requester
from app.middlewares.auth import get_requester

router = APIRouter()


@router.get("/list")
async def list_(
    request: Request,
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.list(session, requester, dict(request.query_params))


@router.get("/catalogue")
async def catalogue(
    request: Request,
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.catalogue(session, requester, dict(request.query_params))


@router.post("/create", status_code=201)
async def create(
    body: dict = Body(...),
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.create(session, requester, body)


@router.get("/view/{id}")
async def view(
    id: str,
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.view(session, requester, id)


@router.put("/update/{id}")
async def update(
    id: str,
    body: dict = Body(...),
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.update(session, requester, id, body)


@router.delete("/delete/{id}")
async def delete(
    id: str,
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.delete(session, requester, id)


@router.delete("/destroy/{id}")
async def destroy(
    id: str,
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.destroy(session, requester, id)


@router.put("/restore/{id}")
async def restore(
    id: str,
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.restore(session, requester, id)


# --- non-standard endpoints (append below) ---


@router.patch("/status/{id}")
async def status(
    id: str,
    body: dict = Body(...),
    session: AsyncSession = Depends(get_session),
    requester: Requester = Depends(get_requester),
):
    return await product_controller.status(session, requester, id, body)
