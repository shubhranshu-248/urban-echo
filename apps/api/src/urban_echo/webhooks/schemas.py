from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EndpointIn(BaseModel):
    url: str = Field(min_length=10, max_length=300)
    events: list[str] = Field(min_length=1, max_length=10)


class EndpointOut(BaseModel):
    id: int
    url: str
    events: list[str]
    secret: str
    active: bool
    created_at: datetime
    deliveries: int


class DeliveryOut(BaseModel):
    id: int
    event: str
    payload: dict[str, Any]
    signature: str
    status: str
    created_at: datetime


class AuditRow(BaseModel):
    id: int
    created_at: datetime
    actor: str | None
    actor_role: str | None
    action: str
    target_type: str
    target_id: str
    reason: str | None
    data: dict[str, Any]


class PlatformInfo(BaseModel):
    events: list[str]
    max_endpoints: int
    simulated: bool = True
