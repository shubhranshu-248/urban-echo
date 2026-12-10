"""Typed links between issues and the log of every match suggestion (strategy doc)."""

import uuid
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from urban_echo.core.db import Base, TimestampMixin

LINK_TYPES = ("duplicate", "related", "recurrence")


class IssueLink(TimestampMixin, Base):
    """A typed, non-destructive relation (report 28.2: never merge reports away).

    duplicate: from_issue repeats to_issue (to_issue is canonical).
    related: same place or cause, different problem.
    recurrence: from_issue is the problem coming back after to_issue was fixed.
    """

    __tablename__ = "issue_links"
    __table_args__ = (
        UniqueConstraint("from_issue_id", "to_issue_id", "type"),
        CheckConstraint("from_issue_id <> to_issue_id", name="no_self_link"),
        CheckConstraint(f"type IN {LINK_TYPES!r}", name="link_type"),
        Index("ix_issue_links_to", "to_issue_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    from_issue_id: Mapped[int] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), nullable=False
    )
    to_issue_id: Mapped[int] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reason: Mapped[str | None] = mapped_column(String(500))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)


class MatchCandidate(TimestampMixin, Base):
    """One suggestion shown (or computable) for a report, and what happened to it.

    These rows are free labelled data: precision and recall of each band can be
    measured from them, and later weights can be learned from them (U5 option B).
    """

    __tablename__ = "match_candidates"
    __table_args__ = (
        UniqueConstraint("report_id", "issue_id"),
        Index("ix_match_candidates_band_decision", "band", "decision"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    issue_id: Mapped[int] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), nullable=False
    )
    rank: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    distance_m: Mapped[float] = mapped_column(Float, nullable=False)
    distance_score: Mapped[float] = mapped_column(Float, nullable=False)
    category_score: Mapped[float] = mapped_column(Float, nullable=False)
    text_score: Mapped[float | None] = mapped_column(Float)
    time_score: Mapped[float] = mapped_column(Float, nullable=False)
    total: Mapped[float] = mapped_column(Float, nullable=False)
    band: Mapped[str] = mapped_column(String(10), nullable=False)
    weights_version: Mapped[str] = mapped_column(String(20), nullable=False)
    # accepted: the reporter linked to it; rejected: shown or computed but not chosen.
    decision: Mapped[str] = mapped_column(String(10), nullable=False)
    decided_by: Mapped[str] = mapped_column(String(20), nullable=False, default="reporter")
