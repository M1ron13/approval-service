from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment / .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "approval-service"
    env: str = "local"
    log_level: str = "INFO"

    # Async SQLAlchemy database URL. Tests override this with an in-memory SQLite URL.
    database_url: str = "postgresql+asyncpg://approval:approval@localhost:5432/approval"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
