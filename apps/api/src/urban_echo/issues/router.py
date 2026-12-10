from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from urban_echo.core import perf
from urban_echo.core.db import get_db
from urban_echo.identity.deps import optional_user, viewer
from urban_echo.identity.models import User
from urban_echo.issues import service
from urban_echo.issues.schemas import IssueDetail, IssuePage, NearbyIssue
from urban_echo.lifecycle import service as lifecycle

router = APIRouter(prefix="/issues", tags=["issues"])


def _bbox(raw: str | None) -> tuple[float, float, float, float] | None:
    if not raw:
        return None
    try:
        a, b, c, d = (float(x) for x in raw.split(","))
    except ValueError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="bbox must be minLng,minLat,maxLng,maxLat"
        ) from None
    if not (-180 <= a < c <= 180 and -90 <= b < d <= 90):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid bbox.")
    return a, b, c, d


@router.get("", response_model=IssuePage)
def list_issues(
    bbox: str | None = None,
    category: Annotated[list[str] | None, Query()] = None,
    status_group: Annotated[str, Query(alias="status", pattern="^(open|resolved|all)$")] = "open",
    q: Annotated[str | None, Query(max_length=80)] = None,
    sort: Annotated[str, Query(pattern="^(priority|recent)$")] = "priority",
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
    public: Annotated[bool, Query(description="Anonymous view, cacheable at the edge")] = False,
    *,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User | None = Depends(viewer),
) -> IssuePage:
    lifecycle.maybe_sweep(db)
    if perf.wants_public(request):
        perf.cache_public(response)
    items, total = service.list_issues(
        db,
        user,
        bbox=_bbox(bbox),
        categories=category or [],
        status_group=status_group,
        q=q,
        limit=limit,
        offset=offset,
        sort=sort,
    )
    return IssuePage(items=items, total=total)


@router.get("/nearby", response_model=list[NearbyIssue])
def nearby(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    category_id: int | None = None,
    q: Annotated[
        str | None, Query(max_length=1000, description="Draft description, for text matching")
    ] = None,
    db: Session = Depends(get_db),
    user: User | None = Depends(optional_user),
) -> list[NearbyIssue]:
    """Candidate issues for a pin, scored and explained (matching engine v1)."""
    return service.nearby(db, user, lat, lng, category_id, q)


@router.get("/{issue_id}", response_model=IssueDetail)
def get_issue(
    issue_id: int,
    request: Request,
    response: Response,
    public: Annotated[bool, Query(description="Anonymous view, cacheable at the edge")] = False,
    db: Session = Depends(get_db),
    user: User | None = Depends(viewer),
) -> IssueDetail:
    if perf.wants_public(request):
        perf.cache_public(response)
    detail = service.get_detail(db, user, issue_id)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Issue not found.")
    return detail
