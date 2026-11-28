from pydantic import BaseModel

from app.schemas.revisions import RevisionItem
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


class DashboardRevision(BaseModel):
    count: int  # overdue + due today
    items: list[RevisionItem]  # the first few, oldest due date first


class DashboardOut(BaseModel):
    today: str
    tasks: DashboardTasks
    overdue_count: int
    exams: list[DashboardExam]  # upcoming exams first (nearest date first)
    revision: DashboardRevision
