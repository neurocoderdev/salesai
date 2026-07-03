"""System routes — health and readiness. No authentication required."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.session import get_session
from app.lib.response import ServerResponse
from app.messages import ErrorMessages, Messages

router = APIRouter()


@router.get("/system/health")
async def health(session: AsyncSession = Depends(get_session)):
    db_ok = True
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    payload = {"is_healthy_db": db_ok}
    if not db_ok:
        return JSONResponse(
            status_code=503, content=ServerResponse.error(ErrorMessages.SERVICE_UNAVAILABLE, payload)
        )
    return ServerResponse.success(Messages.HEALTHY, payload)


@router.get("/system/ready")
async def ready():
    return ServerResponse.success(
        Messages.READY,
        {
            "app_name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "app_slug": settings.APP_SLUG,
            "route_version": settings.ROUTE_VERSION,
            "t": datetime.now(timezone.utc).isoformat(),
            "status": True,
        },
    )
