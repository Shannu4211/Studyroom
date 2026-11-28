from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

from app.core.timeutil import as_utc

MIN_PASSWORD = 8  # for new passwords. Older accounts with 6–7 characters can still log in.
MAX_PASSWORD = 128

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=50)]
TargetExam = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]


class UserCreate(BaseModel):
    name: Name
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)
    target_exam: TargetExam | None = None  # e.g. "UPSC CSE 2027"

    @field_validator("target_exam")
    @classmethod
    def _empty(cls, v):
        return v or None


class UserUpdate(BaseModel):
    """Profile edit: send only what changed. null (or "") clears the target exam."""

    name: Name | None = None
    target_exam: TargetExam | None = None

    @field_validator("target_exam")
    @classmethod
    def _empty(cls, v):
        return v or None


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD)
    new_password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class UserOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    target_exam: str | None = None
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


def user_to_out(doc: dict) -> UserOut:
    """Convert a MongoDB user document into the public response shape."""
    return UserOut(
        id=str(doc["_id"]),
        name=doc["name"],
        email=doc["email"],
        target_exam=doc.get("target_exam"),
        created_at=as_utc(doc["created_at"]),
    )
