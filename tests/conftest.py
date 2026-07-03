"""Test configuration.

Forces a throwaway SQLite database and a fixed JWT secret BEFORE any app module
(and thus `app.config`) is imported, so tests never touch a real Postgres.
"""

import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./_pytest.db"
os.environ["JWT_SECRET"] = "pytest-secret-key-at-least-32-bytes-long!"
os.environ["APP_SLUG"] = "sales"

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402


@pytest_asyncio.fixture
async def client():
    """A fresh app + empty schema + httpx client for each test."""
    from httpx import ASGITransport, AsyncClient

    import app.models  # noqa: F401
    from app.db.session import Base, engine
    from app.main import app

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def prefix():
    from app.config import settings

    return settings.api_prefix
