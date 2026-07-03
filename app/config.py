"""Application configuration.

Loaded once from the environment (and `.env`) and validated by pydantic-settings.
Access the singleton via `from app.config import settings` — the Python
equivalent of the old `env.get("KEY")`.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["development", "staging", "production", "local", "test"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # --- App ---
    APP_NAME: str = "SalesAI"
    APP_SLUG: str = "salesai"
    ROUTE_VERSION: str = "v1"
    APP_ENV: AppEnv = "development"
    APP_VERSION: str = "2.0.0"

    HOST: str = "0.0.0.0"
    PORT: int = 3000

    LOG_LEVEL: str = "INFO"

    # --- Database (PostgreSQL) ---
    # Async driver form is required by SQLAlchemy async engine.
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/salesai"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # --- Auth / JWT ---
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "salesai"
    JWT_EXPIRES_MINUTES: int = 60 * 24  # 1 day

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def api_prefix(self) -> str:
        return f"/{self.ROUTE_VERSION}/{self.APP_SLUG}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
