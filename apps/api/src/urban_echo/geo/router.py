import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, InternalError
from sqlalchemy.orm import Session

from urban_echo.core import audit, perf
from urban_echo.core.db import get_db
from urban_echo.geo.models import Area
from urban_echo.geo.schemas import AreaIn, AreaOut, AreaSummary
from urban_echo.identity.deps import require_roles
from urban_echo.identity.models import Role, User

router = APIRouter(prefix="/areas", tags=["geo"])


@router.get("", response_model=list[AreaSummary])
def list_areas(response: Response, db: Session = Depends(get_db)) -> list[AreaSummary]:
    perf.cache_public(response, perf.SHARED)
    rows = db.execute(select(Area.id, Area.slug, Area.name, Area.parent_id).order_by(Area.name))
    return [AreaSummary(id=r.id, slug=r.slug, name=r.name, parent_id=r.parent_id) for r in rows]


@router.get("/{slug}", response_model=AreaOut)
def get_area(slug: str, response: Response, db: Session = Depends(get_db)) -> AreaOut:
    perf.cache_public(response, perf.SHARED)
    row = db.execute(
        select(
            Area.id, Area.slug, Area.name, Area.parent_id, func.ST_AsGeoJSON(Area.boundary, 6)
        ).where(Area.slug == slug)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Area not found.")
    return AreaOut(
        id=row[0], slug=row[1], name=row[2], parent_id=row[3], boundary=json.loads(row[4])
    )


@router.post("", response_model=AreaSummary, status_code=status.HTTP_201_CREATED)
def create_area(
    body: AreaIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(Role.ADMIN)),
) -> AreaSummary:
    if db.scalar(select(Area.id).where(Area.slug == body.slug)):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="An area with this slug exists.")
    if body.parent_id is not None and db.get(Area, body.parent_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Invalid parent area.")
    geom = func.ST_Multi(func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(body.boundary)), 4326))
    try:
        valid = db.scalar(select(func.ST_IsValid(geom)))
    except (DataError, InternalError):
        db.rollback()
        valid = False
    if not valid:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Boundary is not a valid polygon."
        )
    area = Area(slug=body.slug, name=body.name, parent_id=body.parent_id, boundary=geom)
    db.add(area)
    db.flush()
    audit.record(
        db, actor_id=admin.id, action="area.created", target_type="area", target_id=str(area.id)
    )
    db.commit()
    return AreaSummary(id=area.id, slug=area.slug, name=area.name, parent_id=area.parent_id)
