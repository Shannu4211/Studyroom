from pydantic import BaseModel, Field, field_validator

from app.core.timeutil import check_date_str

MAX_SCHEDULED = 1000  # most topics one list request returns
DEFAULT_UPCOMING_DAYS = 14
MAX_UPCOMING_DAYS = 90


class RevisionItem(BaseModel):
    topic_id: str
    topic_name: str
    subject_id: str
    subject_name: str | None = None
    exam_id: str
    exam_name: str | None = None
    due_date: str  # "YYYY-MM-DD"
    days: int  # days from today until due_date: negative = overdue, 0 = today
    revision_number: int  # which revision this is: 1 to 4
    total_revisions: int  # always 4


class RevisionList(BaseModel):
    today: str
    days: int  # how many days ahead "upcoming" looks
    overdue: list[RevisionItem]  # oldest first
    due_today: list[RevisionItem]
    upcoming: list[RevisionItem]  # soonest first
    later_count: int  # revisions due after the upcoming window
    fully_revised: int  # done topics with all 4 revisions finished
    unscheduled: int  # done topics with no revision date yet (e.g. finished before the revision planner existed)
    truncated: bool  # true if there were more than MAX_SCHEDULED topics to show


class TodayBody(BaseModel):
    today: str  # the user's own date, "YYYY-MM-DD"

    @field_validator("today")
    @classmethod
    def _today(cls, v):
        return check_date_str(v)


MAX_POSTPONE_DAYS = 30


class PostponeBody(TodayBody):
    days: int = Field(ge=1, le=MAX_POSTPONE_DAYS)  # move the revision to today + this many days


class ScheduleExistingBody(TodayBody):
    exam_id: str | None = None  # only this exam's topics (optional)


class RevisionResult(BaseModel):
    topic_id: str
    revision_stage: int  # revisions finished now
    next_revision_at: str | None  # null when fully revised
    fully_revised: bool


class ScheduleResult(BaseModel):
    scheduled: int
