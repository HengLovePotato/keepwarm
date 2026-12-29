"""Runtime configuration, read from environment variables (and an optional .env file)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://keepwarm:keepwarm@localhost:5432/keepwarm"
    # Comma-separated list of browser origins allowed to call the API with cookies.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cookie_secure: bool = False
    session_days: int = Field(default=14, ge=1, le=90)
    login_max_failures: int = Field(default=5, ge=1)
    login_lock_minutes: int = Field(default=10, ge=1)
    invite_days: int = Field(default=7, ge=1, le=30)
    # Freeze the clock (ISO 8601 with offset) for demos and end-to-end tests.
    fake_now: str | None = None
    log_level: str = "INFO"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
