import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from urban_echo.reports.models import ObservationType


class ReportCreateIn(BaseModel):
    category_id: int
    description: str = Field(min_length=10, max_length=1000)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    hazard_flags: list[str] = Field(default_factory=list, max_length=12)
    observation_type: ObservationType = ObservationType.NEW
    issue_id: int | None = Field(
        default=None, description="Link to an existing issue instead of creating one."
    )
    evidence_ids: list[uuid.UUID] = Field(default_factory=list, max_length=4)
    idempotency_key: uuid.UUID
    match_reason: dict[str, Any] | None = Field(
        default=None, description="Why the reporter linked to this issue (shown suggestion data)."
    )

    @field_validator("description")
    @classmethod
    def tidy(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 10:
            raise ValueError("Please describe what you see in at least 10 characters.")
        return v


class EvidenceOut(BaseModel):
    id: uuid.UUID
    url: str
    width: int
    height: int
    provenance: dict[str, Any]


class ReportCreatedOut(BaseModel):
    report_id: int
    issue_id: int
    issue_ref: str
    created_issue: bool
    held_for_review: bool
    pii_flags: list[str]


class MyReportOut(BaseModel):
    id: int
    issue_id: int
    issue_ref: str
    issue_title: str
    issue_status: str
    observation_type: str
    description: str
    moderation_state: str
    moderation_reason: str | None
    appealed: bool
    appeal_outcome: str | None
    created_at: datetime
