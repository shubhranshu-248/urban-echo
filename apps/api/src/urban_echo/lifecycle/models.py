"""Fix claims with their verification outcome, and typed context notes on issues."""

import enum
import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from urban_echo.core.db import Base, TimestampMixin


class Outcome(enum.StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    NEEDS_MORE_EVIDENCE = "needs_more_evidence"
    PARTIALLY_RESOLVED = "partially_resolved"
    DISPUTED = "disputed"  # a resident reported it still there during the challenge window


class Resolution(TimestampMixin, Base):
    """A claimed fix. "Resolution submitted" is never "verified" (report 28)."""

    __tablename__ = "resolutions"
    __table_args__ = (Index("ix_resolutions_issue_created", "issue_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), nullable=False
    )
    submitted_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    challenge_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False, default=Outcome.PENDING.value)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(String(500))


NOTE_KINDS = (
    "worse_at_night",
    "here_since",
    "access_blocked",
    "safety_risk",
    "smell_or_health",
    "other",
)


class IssueNote(TimestampMixin, Base):
    """Typed context (U14 B): structured first, optional text through the privacy screen."""

    __tablename__ = "issue_notes"
    __table_args__ = (Index("ix_issue_notes_issue_created", "issue_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_id: Mapped[int] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    since: Mapped[date | None] = mapped_column(Date)
    text: Mapped[str | None] = mapped_column(String(300))
    # unreviewed | approved | held | rejected (same meaning as for reports)
    moderation_state: Mapped[str] = mapped_column(String(12), nullable=False, default="unreviewed")
    pii_flags: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
