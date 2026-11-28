from datetime import date, datetime, timezone

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.timeutil import as_utc, check_date_str

# Limits keep us far below the free 512 MB Atlas storage (a session is ~200 bytes).
MAX_SESSIONS_PER_USER = 20_000
MAX_SESSION_MINUTES = 480


def _to_utc_ms(value: datetime) -> datetime:
    """UTC, and cut to milliseconds (MongoDB stores milliseconds).
    Same start and end then always means the same session, which the duplicate check relies on."""
    value = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return value.replace(microsecond=value.microsecond // 1000 * 1000)


class SessionCreate(BaseModel):
    minutes: int = Field(ge=1, le=MAX_SESSION_MINUTES)  # minutes actually studied
    started_at: datetime
    ended_at: datetime
    date: str  # the user's local day, "YYYY-MM-DD" (the server runs on UTC, so it can't know)
    topic_id: str | None = None  # if set, the subject is filled in automatically
    subject_id: str | None = None

    @field_validator("started_at", "ended_at")
    @classmethod
    def _utc(cls, v):
        return _to_utc_ms(v)

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)

    @model_validator(mode="after")
    def _consistent(self):
        if self.started_at >= self.ended_at:
            raise ValueError("started_at must be before ended_at")
        # Pauses make the time between start and end longer than the minutes studied, never shorter.
        available = (self.ended_at - self.started_at).total_seconds() / 60
        if self.minutes > available + 1:
            raise ValueError("minutes is longer than the time between started_at and ended_at")
        # Time zones differ by at most a day from UTC.
        if abs((date.fromisoformat(self.date) - self.ended_at.date()).days) > 1:
            raise ValueError("date does not match ended_at")
        return self


class SessionOut(BaseModel):
    id: str
    minutes: int
    started_at: datetime
    ended_at: datetime
    date: str
    topic_id: str | None = None
    topic_name: str | None = None
    subject_id: str | None = None
    subject_name: str | None = None


class SessionList(BaseModel):
    items: list[SessionOut]
    total: int


def session_to_out(doc: dict, topic_name: str | None = None, subject_name: str | None = None) -> SessionOut:
    return SessionOut(
        id=str(doc["_id"]),
        minutes=doc["minutes"],
        started_at=as_utc(doc["started_at"]),
        ended_at=as_utc(doc["ended_at"]),
        date=doc["date"],
        topic_id=str(doc["topic_id"]) if doc.get("topic_id") else None,
        topic_name=topic_name if doc.get("topic_id") else None,
        subject_id=str(doc["subject_id"]) if doc.get("subject_id") else None,
        subject_name=subject_name if doc.get("subject_id") else None,
    )
