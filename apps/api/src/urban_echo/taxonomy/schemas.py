import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HazardFlag(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_]{2,40}$")
    label: str = Field(min_length=2, max_length=80)
    weight: int = Field(ge=0, le=100)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: str
    parent_id: int | None
    match_radius_m: int
    recurrence_window_days: int
    watch_days: int
    base_severity: int
    privacy_sensitive: bool
    hazard_flags: list[HazardFlag]
    is_active: bool
    sort_order: int


class CategoryIn(BaseModel):
    slug: str
    name: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=300)
    parent_id: int | None = None
    match_radius_m: int = Field(default=50, ge=5, le=2000)
    recurrence_window_days: int = Field(default=180, ge=7, le=1095)
    watch_days: int = Field(default=30, ge=0, le=365)
    base_severity: int = Field(default=50, ge=0, le=100)
    privacy_sensitive: bool = False
    hazard_flags: list[HazardFlag] = Field(default_factory=list, max_length=12)
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)

    @field_validator("slug")
    @classmethod
    def check_slug(cls, v: str) -> str:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", v) or len(v) > 60:
            raise ValueError("Use lowercase letters, digits and single hyphens.")
        return v


class CategoryUpdateIn(CategoryIn):
    reason: str = Field(min_length=3, max_length=300)
