from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from urban_echo.reports.schemas import EvidenceOut


class ActionOut(BaseModel):
    name: str
    reason_required: bool


class TransitionIn(BaseModel):
    action: str = Field(max_length=40)
    reason: str | None = Field(default=None, max_length=500)


class ResolutionIn(BaseModel):
    note: str = Field(min_length=10, max_length=1000, description="What was done.")
    evidence_ids: list[str] = Field(default_factory=list, max_length=4)


class DecisionIn(BaseModel):
    outcome: Literal["verified", "needs_more_evidence", "partially_resolved"]
    reason: str | None = Field(default=None, max_length=500)


class ResolutionOut(BaseModel):
    id: int
    note: str
    submitted_at: datetime
    challenge_until: datetime
    outcome: str
    decided_at: datetime | None
    decision_reason: str | None
    confirmations: int
    submitted_by_me: bool
    photos: list[EvidenceOut]


class NoteIn(BaseModel):
    kind: Literal[
        "worse_at_night", "here_since", "access_blocked", "safety_risk", "smell_or_health", "other"
    ]
    text: str | None = Field(default=None, max_length=300)
    since: date | None = None


class NoteOut(BaseModel):
    id: int
    kind: str
    text: str | None
    since: date | None
    moderation_state: str
    is_mine: bool
    created_at: datetime


class StaffPermissions(BaseModel):
    """What the signed-in viewer may do here. The API re-checks every action."""

    actions: list[ActionOut]
    can_submit_resolution: bool
    can_decide_resolution: bool
    can_edit_title: bool
