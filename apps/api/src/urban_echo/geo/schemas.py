import re
from typing import Any

from pydantic import BaseModel, Field, field_validator


class AreaSummary(BaseModel):
    id: int
    slug: str
    name: str
    parent_id: int | None


class AreaOut(AreaSummary):
    boundary: dict[str, Any]  # GeoJSON MultiPolygon


class AreaIn(BaseModel):
    slug: str
    name: str = Field(min_length=2, max_length=120)
    parent_id: int | None = None
    boundary: dict[str, Any]  # GeoJSON Polygon or MultiPolygon, WGS 84

    @field_validator("slug")
    @classmethod
    def check_slug(cls, v: str) -> str:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", v) or len(v) > 80:
            raise ValueError("Use lowercase letters, digits and single hyphens.")
        return v

    @field_validator("boundary")
    @classmethod
    def check_geojson(cls, v: dict[str, Any]) -> dict[str, Any]:
        if v.get("type") not in {"Polygon", "MultiPolygon"} or "coordinates" not in v:
            raise ValueError("Boundary must be a GeoJSON Polygon or MultiPolygon.")
        return v
