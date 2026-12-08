from pydantic import BaseModel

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


class DashboardOut(BaseModel):
    today: str
    tasks: DashboardTasks
    overdue_count: int
    exams: list[DashboardExam]  # upcoming exams first (nearest date first)
    revision: DashboardRevision
    study: DashboardStudy
