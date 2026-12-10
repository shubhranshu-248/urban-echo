from datetime import date, datetime

from pydantic import BaseModel


class PulseArea(BaseModel):
    slug: str
    name: str


class PulseCounts(BaseModel):
    open: int
    new_30d: int
    verified_30d: int
    recurring_open: int
    issues_total: int
    reports_total: int
    # Reports that joined an existing issue instead of opening a duplicate.
    reports_connected: int


class Durability(BaseModel):
    """Of fixes verified at least WATCH_DAYS ago, how many stayed fixed."""

    verified: int
    held: int
    rate: float | None


class WeekPoint(BaseModel):
    week_start: date
    reported: int
    verified: int


class CategoryPulse(BaseModel):
    slug: str
    open: int
    median_age_days: float | None


class Hotspot(BaseModel):
    lat: float
    lng: float
    issues: int
    top_category: str


class PulseOut(BaseModel):
    generated_at: datetime
    area: PulseArea | None
    counts: PulseCounts
    median_days_to_verified_fix: float | None
    durability: Durability
    weekly: list[WeekPoint]
    categories: list[CategoryPulse]
    hotspots: list[Hotspot]
    hotspot_min_issues: int
    synthetic_share: float


class ActivityItem(BaseModel):
    kind: str
    issue_id: int
    ref: str
    title: str
    category_slug: str
    at: datetime
