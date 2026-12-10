from datetime import datetime
from typing import Any

from pydantic import BaseModel

from urban_echo.lifecycle.schemas import NoteOut, ResolutionOut, StaffPermissions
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
    priority: int
    recurrence_count: int
    synthetic: bool
    evidence_levels: list[str]
    created_at: datetime
    updated_at: datetime
    last_observed_at: datetime


class MatchReason(BaseModel):
    key: str
    metres: int | None = None
    days: int | None = None
    words: list[str] | None = None


class NearbyIssue(IssueSummary):
    distance_m: int
    same_category: bool
    match_score: int
    match_band: str
    match_reasons: list[MatchReason]


class ReportPublic(BaseModel):
    id: int
    observation_type: str
    description: str | None
    moderation_state: str
    created_at: datetime
    is_mine: bool
    synthetic: bool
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


class PriorityPart(BaseModel):
    key: str
    value: int
    weight: float
    points: float
    detail: dict[str, Any]


class IssueLinkOut(BaseModel):
    type: str
    direction: str  # "from": this issue points at the other; "to": the other points here
    issue_id: int
    ref: str
    title: str
    status: str
    reason: str | None
    created_at: datetime


class IssueDetail(IssueSummary):
    area_name: str | None
    hazard_flags: list[str]
    severity_parts: list[ScorePart]
    confidence_parts: list[ScorePart]
    priority_parts: list[PriorityPart]
    priority_hints: list[str]
    links: list[IssueLinkOut]
    watch_until: datetime | None
    resolution: ResolutionOut | None
    notes: list[NoteOut]
    permissions: StaffPermissions
    following: bool
    followers: int
    reports: list[ReportPublic]
    timeline: list[TimelineEvent]


class IssuePage(BaseModel):
    items: list[IssueSummary]
    total: int
