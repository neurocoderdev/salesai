"""Central router registration.

`register(app)` mounts every module router under the API prefix. The CLI edits
this file when scaffolding a module: it inserts an import between the IMPORT
markers and an `include_router` call between the REGISTER markers. Keep the
marker comments intact.
"""

from fastapi import FastAPI

from app.config import settings
from app.modules.auth.router import router as auth_router
from app.routers.system import router as system_router

# ROUTER-IMPORTS-START
from app.routers.product import router as product_router
# ROUTER-IMPORTS-END


def register(app: FastAPI) -> None:
    prefix = settings.api_prefix

    # system + auth are always mounted
    app.include_router(system_router, prefix=prefix, tags=["system"])
    app.include_router(auth_router, prefix=f"{prefix}/auth", tags=["auth"])

    # REGISTER-ROUTES-START
    app.include_router(product_router, prefix=f"{prefix}/products", tags=["product"])
    # REGISTER-ROUTES-END
