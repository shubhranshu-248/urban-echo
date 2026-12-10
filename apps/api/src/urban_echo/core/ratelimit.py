"""Fixed-window rate limiter stored in Postgres.

An in-memory limiter breaks on serverless hosting, where every request may hit a
different instance. One small table keeps the limit shared and needs no Redis.
"""

from datetime import UTC, datetime

from fastapi import HTTPException, Request, status
from sqlalchemy import BigInteger, DateTime, Integer, String, text
from sqlalchemy.orm import Mapped, Session, mapped_column

from urban_echo.core.db import Base


class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    window_start: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


def client_key(request: Request) -> str:
    # Behind a proxy (Vercel), the first X-Forwarded-For entry is the client.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce(db: Session, scope: str, key: str, limit: int, window_seconds: int) -> None:
    now = datetime.now(UTC)
    window = int(now.timestamp()) // window_seconds
    count = db.execute(
        text(
            """
            INSERT INTO rate_limit_buckets (key, window_start, count, updated_at)
            VALUES (:key, :window, 1, :now)
            ON CONFLICT (key, window_start)
            DO UPDATE SET count = rate_limit_buckets.count + 1, updated_at = :now
            RETURNING count
            """
        ),
        {"key": f"{scope}:{key}", "window": window, "now": now},
    ).scalar_one()
    db.commit()
    if count > limit:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a minute and try again.",
            headers={"Retry-After": str(window_seconds)},
        )
