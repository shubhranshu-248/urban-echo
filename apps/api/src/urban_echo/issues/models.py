"""Canonical issues and their append-only event stream.

An Issue is the underlying real-world problem. Many resident Reports can point to
one Issue; reports are never deleted or merged away (report 28.2).
"""

import enum
import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from urban_echo.core.db import Base, TimestampMixin


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, values_callable=lambda x: [m.value for m in x])


class IssueStatus(enum.StrEnum):
    """Lifecycle (strategy doc: state machine). Transitions are enforced in Milestone 4."""

    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    CONFIRMED = "confirmed"
    ACKNOWLEDGED = "acknowledged"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLUTION_SUBMITTED = "resolution_submitted"
    VERIFIED_RESOLVED = "verified_resolved"
    WATCHING = "watching"
    CLOSED = "closed"
    REJECTED = "rejected"


OPEN_STATUSES = frozenset(
    {
        IssueStatus.SUBMITTED,
        IssueStatus.UNDER_REVIEW,
        IssueStatus.CONFIRMED,
        IssueStatus.ACKNOWLEDGED,
        IssueStatus.ASSIGNED,
        IssueStatus.IN_PROGRESS,
        IssueStatus.RESOLUTION_SUBMITTED,
    }
)


class Visibility(enum.StrEnum):
    PUBLIC = "public"
    LIMITED = "limited"  # visible to its reporters and staff only (e.g. held for privacy)
    HIDDEN = "hidden"  # staff only


class Issue(TimestampMixin, Base):
    __tablename__ = "issues"
    __table_args__ = (
        Index("ix_issues_precise_point", "precise_point", postgresql_using="gist"),
        Index("ix_issues_public_point", "public_point", postgresql_using="gist"),
        Index("ix_issues_status_category_updated", "status", "category_id", "updated_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    area_id: Mapped[int | None] = mapped_column(ForeignKey("areas.id"), index=True)
    status: Mapped[IssueStatus] = mapped_column(
        _enum(IssueStatus, "issue_status"), nullable=False, default=IssueStatus.SUBMITTED
    )
    visibility: Mapped[Visibility] = mapped_column(
        _enum(Visibility, "visibility"), nullable=False, default=Visibility.PUBLIC
    )
    # Precise point is restricted to staff and the server's own calculations;
    # public_point is what the map shows (fuzzed for privacy-sensitive categories).
    precise_point: Mapped[Any] = mapped_column(
        Geometry("POINT", srid=4326, spatial_index=False), nullable=False
    )
    public_point: Mapped[Any] = mapped_column(
        Geometry("POINT", srid=4326, spatial_index=False), nullable=False
    )
    severity: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=50)
    confidence: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=20)
    hazard_flags: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # Cached counts for list views; reports and supports remain the source of truth.
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    @property
    def ref(self) -> str:
        return f"UE-{self.id:05d}"


class IssueEvent(TimestampMixin, Base):
    """One timeline for everything that happens to an issue. Never updated or deleted."""

    __tablename__ = "issue_events"
    __table_args__ = (Index("ix_issue_events_issue_created", "issue_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), nullable=False
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_role: Mapped[str | None] = mapped_column(String(20))
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str | None] = mapped_column(String(30))
    reason: Mapped[str | None] = mapped_column(String(500))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
