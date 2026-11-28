from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints, field_validator, model_validator

from app.core.timeutil import as_utc, check_date_str

# Limits keep us far below the free 512 MB Atlas storage (a task is ~200 bytes).
MAX_TASKS_PER_DAY = 100
MAX_TASKS_PER_USER = 10_000
MAX_RANGE_DAYS = 31
MAX_OVERDUE = 100

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Priority = Literal["low", "medium", "high"]
PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}  # smaller = shown first


class TaskCreate(BaseModel):
    title: Title
    date: str  # YYYY-MM-DD
    priority: Priority = "medium"
    topic_id: str | None = None

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)


class TaskUpdate(BaseModel):
    """Every field is optional: send only what changed."""

    title: Title | None = None
    date: str | None = None
    done: bool | None = None
    priority: Priority | None = None
    topic_id: str | None = None  # send null to unlink the topic

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)


class MoveRequest(BaseModel):
    """Move every UNFINISHED task dated on or before `up_to_date` to `to_date`."""

    up_to_date: str
    to_date: str

    @field_validator("up_to_date", "to_date")
    @classmethod
    def _dates(cls, v):
        return check_date_str(v)

    @model_validator(mode="after")
    def _order(self):
        if self.to_date <= self.up_to_date:  # "YYYY-MM-DD" strings sort like dates
            raise ValueError("to_date must be after up_to_date")
        return self


class MoveResult(BaseModel):
    moved: int


class TaskOut(BaseModel):
    id: str
    title: str
    date: str
    done: bool
    priority: Priority
    topic_id: str | None = None
    topic_name: str | None = None
    created_at: datetime


def task_to_out(doc: dict, topic_name: str | None = None) -> TaskOut:
    return TaskOut(
        id=str(doc["_id"]),
        title=doc["title"],
        date=doc["date"],
        done=doc.get("done", False),
        priority=doc.get("priority", "medium"),
        topic_id=str(doc["topic_id"]) if doc.get("topic_id") else None,
        topic_name=topic_name if doc.get("topic_id") else None,
        created_at=as_utc(doc["created_at"]),
    )


def task_sort_key(doc: dict):
    """Order: by day, unfinished first, then high priority first, then oldest first."""
    return (doc["date"], doc.get("done", False), PRIORITY_RANK.get(doc.get("priority", "medium"), 1), doc["created_at"], doc["_id"])
