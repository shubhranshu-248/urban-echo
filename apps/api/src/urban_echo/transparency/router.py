from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from urban_echo.core import perf
from urban_echo.core.db import get_db
from urban_echo.transparency import service
from urban_echo.transparency.schemas import ScorecardOut

router = APIRouter(tags=["transparency"])
SLOW = "max-age=300, stale-while-revalidate=3600"


@router.get("/transparency/scorecard", response_model=ScorecardOut)
def scorecard(response: Response, db: Session = Depends(get_db)) -> ScorecardOut:
    """How each service is doing against its (simulated) targets, from public issues."""
    perf.cache_public(response, SLOW)
    return ScorecardOut.model_validate(service.scorecard(db))


def _download(body: str, media: str, name: str) -> Response:
    r = Response(body, media_type=media)
    r.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    perf.cache_public(r, SLOW)
    return r


@router.get("/open-data/issues.csv", response_class=Response)
def issues_csv(db: Session = Depends(get_db)) -> Response:
    """Public issues as CSV (CC BY 4.0). No reporters, no free text."""
    return _download(service.issues_csv(db), "text/csv; charset=utf-8", "urban-echo-issues.csv")


@router.get("/open-data/issues.geojson", response_class=Response)
def issues_geojson(db: Session = Depends(get_db)) -> Response:
    """Public issues as GeoJSON points (CC BY 4.0)."""
    return _download(
        service.issues_geojson(db), "application/geo+json", "urban-echo-issues.geojson"
    )
