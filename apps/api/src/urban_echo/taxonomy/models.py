"""Issue categories. Matching, recurrence and privacy rules are tuned per category."""

from typing import Any

from sqlalchemy import Boolean, ForeignKey, Integer, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from urban_echo.core.db import Base, TimestampMixin


class Category(TimestampMixin, Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    # Display text is resolved on the frontend from `category.<slug>` translation keys;
    # `name` is the fallback and the admin-facing label.
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))

    # Tuning used from Milestone 3 onward (strategy doc, data model section).
    match_radius_m: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    recurrence_window_days: Mapped[int] = mapped_column(Integer, nullable=False, default=180)
    watch_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    base_severity: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=50)
    privacy_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Hazard checklist offered to reporters: [{"key": "...", "label": "...", "weight": 0-100}]
    hazard_flags: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
