from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints, field_validator

from app.core.revision import as_date_str
from app.core.timeutil import as_utc, check_date_str

# A name: trimmed, 1–200 characters.
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]

TopicStatus = Literal["not_started", "in_progress", "done"]


class Progress(BaseModel):
    total: int
    done: int
    percent: int  # 0–100


# ---------- Exams ----------
class ExamCreate(BaseModel):
    name: Name
    exam_date: str | None = None

    @field_validator("exam_date")
    @classmethod
    def _validate_date(cls, v):
        return check_date_str(v)


class ExamUpdate(BaseModel):
    name: Name | None = None
    exam_date: str | None = None  # send null to clear it

    @field_validator("exam_date")
    @classmethod
    def _validate_date(cls, v):
        return check_date_str(v)


class ExamOut(BaseModel):
    id: str
    name: str
    exam_date: str | None = None
    created_at: datetime
    progress: Progress
    catalog_id: str | None = None  # set when the exam was added from the exam library


# ---------- Subjects ----------
class SubjectCreate(BaseModel):
    name: Name


class SubjectUpdate(BaseModel):
    name: Name


class SubjectBrief(BaseModel):
    """A subject plus its exam name, for dropdowns."""

    id: str
    exam_id: str
    exam_name: str
    name: str


class SubjectOut(BaseModel):
    id: str
    exam_id: str
    name: str
    order: int
    progress: Progress


# ---------- Topics ----------
class TopicCreate(BaseModel):
    name: Name


class TopicUpdate(BaseModel):
    name: Name | None = None
    status: TopicStatus | None = None
    # The user's own date, "YYYY-MM-DD". Used to schedule the first revision when the topic
    # becomes "done" (the server runs on UTC, so it can't know the user's day).
    today: str | None = None

    @field_validator("today")
    @classmethod
    def _validate_today(cls, v):
        return check_date_str(v)


class TopicOut(BaseModel):
    id: str
    subject_id: str
    exam_id: str
    name: str
    status: TopicStatus
    notes_count: int
    last_studied_at: datetime | None = None
    next_revision_at: str | None = None  # "YYYY-MM-DD": the day the next revision is due
    revision_stage: int = 0  # revisions finished so far (0 to 4)
    order: int


# ---------- Converters (MongoDB document -> response) ----------
def make_progress(total: int = 0, done: int = 0) -> Progress:
    percent = round(done * 100 / total) if total else 0
    return Progress(total=total, done=done, percent=percent)


def exam_to_out(doc: dict, progress: Progress) -> ExamOut:
    return ExamOut(
        id=str(doc["_id"]),
        name=doc["name"],
        exam_date=doc.get("exam_date"),
        created_at=as_utc(doc["created_at"]),
        progress=progress,
        catalog_id=doc.get("catalog_id"),
    )


def subject_to_out(doc: dict, progress: Progress) -> SubjectOut:
    return SubjectOut(
        id=str(doc["_id"]),
        exam_id=str(doc["exam_id"]),
        name=doc["name"],
        order=doc.get("order", 0),
        progress=progress,
    )


def topic_to_out(doc: dict) -> TopicOut:
    return TopicOut(
        id=str(doc["_id"]),
        subject_id=str(doc["subject_id"]),
        exam_id=str(doc["exam_id"]),
        name=doc["name"],
        status=doc["status"],
        notes_count=doc.get("notes_count", 0),
        last_studied_at=as_utc(doc.get("last_studied_at")),
        next_revision_at=as_date_str(doc.get("next_revision_at")),
        revision_stage=doc.get("revision_stage", 0),
        order=doc.get("order", 0),
    )
