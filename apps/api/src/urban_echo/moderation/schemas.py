from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from urban_echo.reports.schemas import EvidenceOut


class QueueItem(BaseModel):
    report_id: int
    issue_id: int
    issue_ref: str
    issue_title: str
    issue_status: str
    priority: int
    observation_type: str
    description: str
    moderation_state: str
    pii_flags: list[str]
    synthetic: bool
    appeal_reason: str | None
    created_at: datetime
    photos: list[EvidenceOut]


class HeldNote(BaseModel):
    id: int
    issue_id: int
    kind: str
    text: str | None
    pii_flags: list[str]
    created_at: datetime


class QueueOut(BaseModel):
    reports: list[QueueItem]
    notes: list[HeldNote]
    reject_reasons: list[str]
    hold_reasons: list[str]


class ModerateIn(BaseModel):
    action: Literal["approve", "hold", "reject"]
    reason: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=500)


class AppealIn(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


class AppealDecisionIn(BaseModel):
    overturn: bool
    note: str = Field(min_length=3, max_length=500)


class NoteModerateIn(BaseModel):
    action: Literal["approve", "reject"]


class UserRow(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    status: str
    created_at: datetime
