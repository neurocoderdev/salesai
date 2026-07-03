"""FastAPI application factory and entrypoint.

Run with:  uvicorn app.main:app --reload
"""

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

# populate SQLAlchemy metadata (all models must be imported)
import app.models  # noqa: F401
from app.config import settings
from app.logging import log
from app.middlewares.error_handler import register_error_handlers
from app.routers.registry import register


@asynccontextmanager
async def lifespan(_app: FastAPI):
    log.info("Starting %s (%s)", settings.APP_NAME, settings.APP_ENV)
    yield
    # Dispose the engine so the async connection pool closes all DB
    # connections; otherwise shutdown hangs waiting on lingering tasks.
    from app.db.session import engine

    await engine.dispose()
    log.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    register_error_handlers(application)

    @application.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        return response

    @application.get("/")
    async def root():
        return {"message": f"{settings.APP_NAME} is running"}

    register(application)
    return application


app = create_app()
