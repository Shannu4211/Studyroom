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


MAX_DAILY_GOAL = 720  # 12 hours


class UserUpdate(BaseModel):
    """Profile edit: send only what changed. null (or "") clears the target exam."""

    name: Name | None = None
    target_exam: TargetExam | None = None
    # Minutes of study per day. 0 = no goal. Otherwise 15 to 720 (12 hours).
    daily_goal_minutes: int | None = Field(default=None, ge=0, le=MAX_DAILY_GOAL)

    @field_validator("target_exam")
    @classmethod
    def _empty(cls, v):
        return v or None

    @field_validator("daily_goal_minutes")
    @classmethod
    def _goal(cls, v):
        if v is not None and 0 < v < 15:
            raise ValueError("A daily goal must be 0 (no goal) or at least 15 minutes")
        return v


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=MAX_PASSWORD)
    new_password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class DeleteAccount(BaseModel):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD)
    confirm: str  # must be the word DELETE, so it can't happen by accident


class UserOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    target_exam: str | None = None
    daily_goal_minutes: int = 0  # 0 = no daily study goal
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
        daily_goal_minutes=doc.get("daily_goal_minutes", 0),
        created_at=as_utc(doc["created_at"]),
    )
