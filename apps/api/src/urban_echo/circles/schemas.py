from datetime import datetime

from pydantic import BaseModel, Field

from urban_echo.issues.schemas import IssueSummary


class CircleIn(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    description: str = Field(default="", max_length=300)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_m: int = Field(ge=200, le=2000)


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=16)


class CircleRow(BaseModel):
    id: int
    name: str
    role: str
    members: int
    open_issues: int
    synthetic: bool


class DemoInvite(BaseModel):
    name: str
    invite_code: str


class CircleList(BaseModel):
    items: list[CircleRow]
    demo: DemoInvite | None


class TopIssue(BaseModel):
    issue: IssueSummary
    sla_state: str | None


class WalkStop(BaseModel):
    issue_id: int
    ref: str
    title: str
    category_slug: str
    lat: float
    lng: float
    challenge_until: datetime
    challenge_open: bool
    from_previous_m: int


class CircleDetail(BaseModel):
    id: int
    name: str
    description: str
    lat: float
    lng: float
    radius_m: int
    role: str
    members: int
    invite_code: str
    synthetic: bool
    open_issues: int
    overdue: int
    top_open: list[TopIssue]
    walk: list[WalkStop]
