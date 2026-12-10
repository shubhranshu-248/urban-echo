from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from urban_echo.core import perf
from urban_echo.core.db import get_db
from urban_echo.insights import service
from urban_echo.insights.schemas import ActivityItem, PulseOut

router = APIRouter(tags=["insights"])

# Aggregates move slowly; a minute at the edge spares the database on busy demo days.
PULSE_CACHE = "max-age=60, stale-while-revalidate=600"


@router.get("/pulse", response_model=PulseOut)
def get_pulse(
    response: Response,
    area: Annotated[str | None, Query(max_length=80)] = None,
    db: Session = Depends(get_db),
) -> PulseOut:
    """Neighbourhood Pulse: public aggregates for the city or one area."""
    out = service.pulse(db, area)
    if out is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Area not found.")
    perf.cache_public(response, PULSE_CACHE)
    return out


@router.get("/activity", response_model=list[ActivityItem])
def get_activity(
    response: Response,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    db: Session = Depends(get_db),
) -> list[ActivityItem]:
    """Recent public moments across the city, without names."""
    perf.cache_public(response, "max-age=15, stale-while-revalidate=300")
    return service.activity(db, limit)
