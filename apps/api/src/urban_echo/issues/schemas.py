from datetime import datetime
from typing import Any

from pydantic import BaseModel

from urban_echo.reports.schemas import EvidenceOut


class Point(BaseModel):
    lat: float
    lng: float


class IssueSummary(BaseModel):
    id: int
    ref: str
    title: str
    category_id: int
    category_slug: str
    status: str
    visibility: str
    point: Point
    approximate_location: bool
    report_count: int
    severity: int
    confidence: int
    evidence_levels: list[str]
    created_at: datetime
    updated_at: datetime
    last_observed_at: datetime


class NearbyIssue(IssueSummary):
    distance_m: int
    same_category: bool


class ReportPublic(BaseModel):
    id: int
    observation_type: str
    description: str | None
    moderation_state: str
    created_at: datetime
    is_mine: bool
    photos: list[EvidenceOut]


class TimelineEvent(BaseModel):
    type: str
    actor_role: str | None
    from_status: str | None
    to_status: str | None
    reason: str | None
    data: dict[str, Any]
    created_at: datetime


class ScorePart(BaseModel):
    key: str
    points: int


class IssueDetail(IssueSummary):
    area_name: str | None
    hazard_flags: list[str]
    severity_parts: list[ScorePart]
    confidence_parts: list[ScorePart]
    reports: list[ReportPublic]
    timeline: list[TimelineEvent]


class IssuePage(BaseModel):
    items: list[IssueSummary]
    total: int
