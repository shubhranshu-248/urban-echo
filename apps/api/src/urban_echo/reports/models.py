"""Resident observations (Reports) and their evidence files."""

import enum
import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from urban_echo.core.db import Base, TimestampMixin
from urban_echo.issues.models import Visibility


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, values_callable=lambda x: [m.value for m in x])


class ObservationType(enum.StrEnum):
    """Upgrade U3: typed observations make community verification structured data."""

    NEW = "new"
    STILL_PRESENT = "still_present"
    LOOKS_FIXED = "looks_fixed"
    GOT_WORSE = "got_worse"


class ModerationState(enum.StrEnum):
    UNREVIEWED = "unreviewed"
    APPROVED = "approved"
    HELD = "held"  # automatically held, e.g. possible personal data in the text
    REJECTED = "rejected"


class Report(TimestampMixin, Base):
    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("reporter_id", "idempotency_key", name="uq_reports_reporter_idempotency"),
        Index("ix_reports_precise_point", "precise_point", postgresql_using="gist"),
        Index("ix_reports_reporter_created", "reporter_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("issues.id"), index=True, nullable=False)
    reporter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    observation_type: Mapped[ObservationType] = mapped_column(
        _enum(ObservationType, "observation_type"), nullable=False, default=ObservationType.NEW
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    precise_point: Mapped[Any] = mapped_column(
        Geometry("POINT", srid=4326, spatial_index=False), nullable=False
    )
    hazard_flags: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    visibility: Mapped[Visibility] = mapped_column(
        _enum(Visibility, "visibility"), nullable=False, default=Visibility.PUBLIC
    )
    moderation_state: Mapped[ModerationState] = mapped_column(
        _enum(ModerationState, "moderation_state"),
        nullable=False,
        default=ModerationState.UNREVIEWED,
    )
    # What the privacy screen found, e.g. ["phone_number"]. Never the matched text itself.
    pii_flags: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    idempotency_key: Mapped[uuid.UUID] = mapped_column(nullable=False)
    # Matching explanation recorded when the reporter chose an existing issue (M3 expands this).
    link_reason: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # Moderation decision (U16): a code from the reason taxonomy plus an optional note.
    moderated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    moderated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_reason: Mapped[str | None] = mapped_column(String(40))
    moderation_note: Mapped[str | None] = mapped_column(String(500))
    # One appeal per rejected report; a different moderator decides it.
    appeal_reason: Mapped[str | None] = mapped_column(String(500))
    appealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    appeal_outcome: Mapped[str | None] = mapped_column(String(10))  # upheld | overturned
    # Written by the scenario generator for the demo; labelled in the UI.
    synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )


class EvidenceType(enum.StrEnum):
    OBSERVATION = "observation"
    RESOLUTION = "resolution"


class Evidence(TimestampMixin, Base):
    __tablename__ = "evidence"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[int | None] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL"), index=True
    )
    uploader_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    evidence_type: Mapped[EvidenceType] = mapped_column(
        _enum(EvidenceType, "evidence_type"), nullable=False, default=EvidenceType.OBSERVATION
    )
    storage_key: Mapped[str] = mapped_column(String(300), nullable=False)
    media_type: Mapped[str] = mapped_column(String(40), nullable=False)
    bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # Upgrade U2: only the plausibility result of the photo's own GPS/time is kept,
    # never the coordinates. {"source": "device", "distance_m": 18, "age_days": 0}
    provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    hidden: Mapped[bool] = mapped_column(default=False, nullable=False)
    # Photos attached to a claimed fix instead of a report.
    resolution_id: Mapped[int | None] = mapped_column(
        ForeignKey("resolutions.id", ondelete="SET NULL"), index=True
    )
