"""Global exception handlers mapping errors to the response envelope."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.config import settings
from app.errors.http import HttpError, InternalServerError
from app.lib.response import ServerResponse
from app.logging import log


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HttpError)
    async def _http_error(_request: Request, exc: HttpError):
        if exc.status >= 500:
            log.error("%s: %s", exc.__class__.__name__, exc.message)
        return JSONResponse(
            status_code=exc.status,
            content=ServerResponse.error(exc.message, exc.render()),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError):
        errors = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]}
            for e in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=ServerResponse.error("Validation failed", errors),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_request: Request, exc: Exception):
        log.exception("Unhandled error: %s", exc)
        err = InternalServerError()
        detail = str(exc) if not settings.is_production else None
        return JSONResponse(
            status_code=err.status,
            content=ServerResponse.error(err.message, err.render(), {"detail": detail} if detail else {}),
        )
