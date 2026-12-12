from typing import Literal

from pydantic import BaseModel

from app.schemas.readiness import Readiness
from app.schemas.revisions import RevisionItem
from app.schemas.stats import DayMinutes, Streak
from app.schemas.syllabus import Progress
from app.schemas.tasks import TaskOut

REVISION_PREVIEW = 5  # how many due topics the dashboard lists


class DashboardTasks(BaseModel):
    total: int
    done: int
    items: list[TaskOut]


class DashboardExam(BaseModel):
    id: str
    name: str
    exam_date: str | None = None
    days_left: int | None = None  # null when there is no date. Negative = date has passed.
    progress: Progress
    readiness: Readiness | None = None  # the readiness score (update #21)


class DashboardStudy(BaseModel):
    """Study time from the focus timer. The same numbers as the Timer's Stats tab."""

    today_minutes: int
    week_minutes: int  # Monday to Sunday
    streak: Streak
    daily: list[DayMinutes]  # the last 7 days, oldest first, ending today
    goal_minutes: int = 0  # the daily study goal (0 = none)


class DashboardRevision(BaseModel):
    count: int  # overdue + due today
    items: list[RevisionItem]  # the first few, oldest due date first


class NextStep(BaseModel):
    """One "what to study next" suggestion (update #20), with the reason it was picked."""

    kind: Literal["revise", "weak", "stalled", "high"]
    reason: str  # e.g. "Revision overdue by 2 days", "Polity averaged 38% in your last 3 mock tests"
    topic_id: str
    topic_name: str
    subject_name: str
    exam_id: str
    exam_name: str


class DashboardOut(BaseModel):
    today: str
    tasks: DashboardTasks
    overdue_count: int
    exams: list[DashboardExam]  # upcoming exams first (nearest date first)
    revision: DashboardRevision
    study: DashboardStudy
    next_steps: list[NextStep] = []  # what to study next: at most 5, most urgent first
