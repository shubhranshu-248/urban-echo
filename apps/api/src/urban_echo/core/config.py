"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="UE_", extra="ignore")

    env: Literal["local", "test", "preview", "production"] = "local"
    database_url: str = "postgresql+psycopg://urban:urban@localhost:5432/urban_echo"

    # Sessions
    session_cookie_name: str = "ue_session"
    session_days: int = 30
    cookie_secure: bool = False  # True on any HTTPS deployment
    # One-click shared demo accounts that can only touch synthetic data (core/demo.py).
    demo_login: bool = True

    # Comma-separated list of browser origins allowed to call the API directly.
    cors_origins: str = "http://localhost:5173"

    # Rate limits (requests per window, per client key)
    auth_rate_limit: int = 10
    auth_rate_window_seconds: int = 60

    # Reports must fall inside this box: min_lng,min_lat,max_lng,max_lat (Nagpur metro).
    service_bbox: str = "78.90,20.95,79.25,21.30"

    # Evidence storage: "local" writes to media_dir (dev/test); "blob" uses a private
    # Vercel Blob store (credentials come from the Vercel project automatically).
    storage_backend: Literal["local", "blob"] = "local"
    media_dir: str = "./media"
    max_upload_bytes: int = 8 * 1024 * 1024

    report_rate_limit: int = 20  # reports per user per hour
    upload_rate_limit: int = 40  # uploads per user per hour

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        a, b, c, d = (float(x) for x in self.service_bbox.split(","))
        return a, b, c, d

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def db_region(self) -> str:
        """The hosting region named in the database host, e.g. Neon's "ap-southeast-1"."""
        host = urlsplit(self.sqlalchemy_url).hostname or ""
        parts = host.split(".")
        for i, part in enumerate(parts):
            if part in ("aws", "azure") and i > 0:
                return f"{part}:{parts[i - 1]}"
        return "local" if host in ("localhost", "127.0.0.1", "db") else "unknown"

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
