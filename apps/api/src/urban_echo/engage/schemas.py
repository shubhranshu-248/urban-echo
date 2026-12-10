from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from urban_echo.issues.schemas import IssueSummary


class ZoneIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_m: int = Field(ge=100, le=2000)
    category_ids: list[int] = Field(default_factory=list, max_length=20)


class ZoneOut(BaseModel):
    id: int
    name: str
    lat: float
    lng: float
    radius_m: int
    category_ids: list[int]
    open_issues: int


class NotificationOut(BaseModel):
    id: int
    kind: str
    issue_id: int
    ref: str
    title: str
    data: dict[str, Any]
    created_at: datetime
    read: bool


class InboxOut(BaseModel):
    items: list[NotificationOut]
    unread: int


class ReadIn(BaseModel):
    ids: list[int] | None = Field(default=None, max_length=200)


class FollowState(BaseModel):
    following: bool
    followers: int


class FollowingOut(BaseModel):
    items: list[IssueSummary]
