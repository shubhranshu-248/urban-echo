"""Urban Echo API entry point."""

import os
import time

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from urban_echo import __version__
from urban_echo.circles.router import router as circles_router
from urban_echo.connect.router import router as connect_router
from urban_echo.core import perf
from urban_echo.core.config import get_settings
from urban_echo.core.csrf import csrf_middleware
from urban_echo.core.db import get_db
from urban_echo.core.storage import VercelHeadersMiddleware
from urban_echo.engage.router import router as engage_router
from urban_echo.geo.router import router as geo_router
from urban_echo.identity.router import router as identity_router
from urban_echo.insights.router import router as insights_router
from urban_echo.issues.router import router as issues_router
from urban_echo.lifecycle.router import router as lifecycle_router
from urban_echo.moderation.router import router as moderation_router
from urban_echo.partner.router import router as partner_router
from urban_echo.reports.router import router as reports_router
from urban_echo.taxonomy.router import router as taxonomy_router
from urban_echo.transparency.router import router as transparency_router
from urban_echo.webhooks.router import router as webhooks_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Urban Echo API",
        version=__version__,
        description="Neighbourhood intelligence platform. Student prototype: partner and "
        "municipal actions are simulated unless stated otherwise.",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    app.middleware("http")(csrf_middleware)
    app.middleware("http")(perf.timing_middleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["content-type", "x-requested-with", "idempotency-key"],
    )
    app.add_middleware(VercelHeadersMiddleware)

    api = APIRouter(prefix="/api/v1")

    @api.get("/health", tags=["system"])
    def health(
        request: Request, response: Response, db: Session = Depends(get_db)
    ) -> dict[str, str]:
        # The footer's status dot asks with ?public=1; a short edge cache keeps page views
        # from waking the database just to say "ok". Monitoring calls stay uncached.
        if perf.wants_public(request):
            perf.cache_public(response, "max-age=30, stale-while-revalidate=300")
        start = time.perf_counter()
        db.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "version": __version__,
            "env": settings.env,
            # Where the function runs and where the database lives (no secrets): the
            # two should be the same region, or every query pays a long round trip.
            "region": os.environ.get("VERCEL_REGION", "local"),
            "db_region": settings.db_region,
            "db_ping_ms": f"{(time.perf_counter() - start) * 1000:.1f}",
        }

    api.include_router(identity_router)
    api.include_router(taxonomy_router)
    api.include_router(geo_router)
    api.include_router(issues_router)
    api.include_router(reports_router)
    api.include_router(connect_router)
    api.include_router(lifecycle_router)
    api.include_router(moderation_router)
    api.include_router(insights_router)
    api.include_router(engage_router)
    api.include_router(partner_router)
    api.include_router(transparency_router)
    api.include_router(circles_router)
    api.include_router(webhooks_router)
    app.include_router(api)
    return app


app = create_app()
