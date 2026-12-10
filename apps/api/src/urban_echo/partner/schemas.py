import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from urban_echo.issues.schemas import IssueSummary


class SlaOut(BaseModel):
    stage: Literal["acknowledge", "fix", "verify"]
    started_at: datetime
    due_at: datetime | None
    state: Literal["on_track", "due_soon", "breached", "paused"]
    target_hours: int


class AssigneeOut(BaseModel):
    id: uuid.UUID
    name: str


class BoardItem(BaseModel):
    issue: IssueSummary
    assignee: AssigneeOut | None
    sla: SlaOut


class Performance(BaseModel):
    days: int
    acknowledged: int
    acknowledged_on_time: int
    median_ack_hours: float | None
    fixes_submitted: int
    fixes_on_time: int


class BoardOut(BaseModel):
    items: list[BoardItem]
    counts: dict[str, int]
    performance: Performance
    simulated_targets: bool = True


class CrewMember(BaseModel):
    id: uuid.UUID
    name: str
    open_jobs: int


class AssignIn(BaseModel):
    assignee_id: uuid.UUID | None = None


class BulkIn(BaseModel):
    issue_ids: list[int] = Field(min_length=1, max_length=50)
    action: Literal["acknowledge", "assign", "start_work"]
    assignee_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=500)


class BulkResult(BaseModel):
    issue_id: int
    ok: bool
    error: str | None = None


class BulkOut(BaseModel):
    done: int
    results: list[BulkResult]
