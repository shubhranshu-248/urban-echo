"""Small PostGIS helpers shared by modules."""

from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import cast, func
from sqlalchemy.sql.elements import ColumnElement

# ~55 m north-south at Nagpur's latitude; used to blur public points of sensitive issues.
PUBLIC_GRID_DEGREES = 0.0005


def make_point(lat: float, lng: float) -> ColumnElement[Any]:
    return func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)


def snap_point(point: Any) -> ColumnElement[Any]:
    return func.ST_SnapToGrid(point, PUBLIC_GRID_DEGREES)


def distance_m(a: Any, b: Any) -> ColumnElement[float]:
    """Metres on the spheroid. Geography casts make distances honest at any latitude."""
    return func.ST_Distance(cast(a, Geography), cast(b, Geography))


def within_m(a: Any, b: Any, metres: float) -> ColumnElement[bool]:
    return func.ST_DWithin(cast(a, Geography), cast(b, Geography), metres)
