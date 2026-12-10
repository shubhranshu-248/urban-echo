from datetime import datetime

from pydantic import BaseModel


class Targets(BaseModel):
    ack_hours: int
    fix_days: int


class CategoryScore(BaseModel):
    slug: str
    name: str
    targets: Targets
    open: int
    median_open_age_days: float | None
    recurring_open: int
    acknowledged: int
    acknowledged_on_time: int
    median_ack_hours: float | None
    fixes_verified: int
    median_days_to_verified_fix: float | None
    durability_tested: int
    durability_held: int


class ScorecardOut(BaseModel):
    generated_at: datetime
    window_days: int
    durability_after_days: int
    categories: list[CategoryScore]
    synthetic_share: float
    simulated_targets: bool
