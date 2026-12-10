"""Request timing and CDN caching helpers.

Every response carries a `Server-Timing` header (total app time, time spent in the
database and the number of queries), so slow pages can be diagnosed from the browser's
network panel without server access.

Public, cookie-independent reads can be cached by Vercel's CDN. The CDN cache key does
not include cookies, so a response is only marked cacheable when it ignores the viewer:
either the data is the same for everyone (categories, areas), or the client asked for the
anonymous view explicitly with `?public=1`.
"""

import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from fastapi import Request, Response
from sqlalchemy import Engine, event


@dataclass
class _Stats:
    queries: int = 0
    db_ms: float = 0.0


_stats: ContextVar[_Stats | None] = ContextVar("ue_perf_stats", default=None)
_started: ContextVar[float] = ContextVar("ue_query_started", default=0.0)


def instrument(engine: Engine) -> None:
    """Count queries and their wall time for the request that issued them."""

    @event.listens_for(engine, "before_cursor_execute")
    def _before(*_: Any) -> None:
        _started.set(time.perf_counter())

    @event.listens_for(engine, "after_cursor_execute")
    def _after(*_: Any) -> None:
        stats = _stats.get()
        if stats is not None:
            stats.queries += 1
            stats.db_ms += (time.perf_counter() - _started.get()) * 1000


async def timing_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    stats = _Stats()
    token = _stats.set(stats)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    finally:
        _stats.reset(token)
    total = (time.perf_counter() - start) * 1000
    response.headers["Server-Timing"] = (
        f'app;dur={total:.1f}, db;dur={stats.db_ms:.1f};desc="{stats.queries} queries"'
    )
    return response


# Fresh for a short while at the edge, then served stale while one request refreshes it.
SHARED = "max-age=300, stale-while-revalidate=86400"
PUBLIC_VIEW = "max-age=15, stale-while-revalidate=600"


def cache_public(response: Response, policy: str = PUBLIC_VIEW) -> None:
    """Let Vercel's CDN (only) cache this response; browsers always revalidate."""
    response.headers["Vercel-CDN-Cache-Control"] = policy
    response.headers["Cache-Control"] = "public, max-age=0, must-revalidate"


def wants_public(request: Request) -> bool:
    return request.query_params.get("public") == "1"
