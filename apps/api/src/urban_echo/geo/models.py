"""Named areas (neighbourhoods, wards) with boundary polygons in WGS 84."""

from geoalchemy2 import Geometry
from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from urban_echo.core.db import Base, TimestampMixin


class Area(TimestampMixin, Base):
    __tablename__ = "areas"
    __table_args__ = (Index("ix_areas_boundary", "boundary", postgresql_using="gist"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("areas.id", ondelete="RESTRICT"))
    boundary: Mapped[object] = mapped_column(
        Geometry("MULTIPOLYGON", srid=4326, spatial_index=False), nullable=False
    )


PLACE_KINDS = ("school", "hospital", "bus_stop", "market", "park")


class Place(TimestampMixin, Base):
    """Public places that raise the stakes of nearby issues (priority context, U7)."""

    __tablename__ = "places"
    __table_args__ = (Index("ix_places_point", "point", postgresql_using="gist"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    point: Mapped[object] = mapped_column(
        Geometry("POINT", srid=4326, spatial_index=False), nullable=False
    )
