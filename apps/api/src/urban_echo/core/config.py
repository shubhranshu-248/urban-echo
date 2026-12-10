"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="UE_", extra="ignore")

    env: Literal["local", "test", "preview", "production"] = "local"
    database_url: str = "postgresql+psycopg://urban:urban@localhost:5432/urban_echo"

    # Sessions
    session_cookie_name: str = "ue_session"
    session_days: int = 30
    cookie_secure: bool = False  # True on any HTTPS deployment

    # Comma-separated list of browser origins allowed to call the API directly.
    cors_origins: str = "http://localhost:5173"

    # Rate limits (requests per window, per client key)
    auth_rate_limit: int = 10
    auth_rate_window_seconds: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def sqlalchemy_url(self) -> str:
        """Accept plain postgres:// URLs from hosting providers and pin the psycopg driver."""
        url = self.database_url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
