import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from urban_echo.identity.models import Role


class RegisterIn(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=60)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("display_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Display name must have at least 2 characters.")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class MeOut(BaseModel):
    """The signed-in user's own view. Email is shown only to its owner."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    role: Role
    is_demo: bool = False


class RoleUpdateIn(BaseModel):
    role: Role
    reason: str = Field(min_length=3, max_length=300)
