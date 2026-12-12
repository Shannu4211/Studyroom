"""Dashboard: everything the home page needs in ONE request.

All numbers are calculated when you ask (no background jobs). Every query filters by user_id.
"""
from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.database import get_db
from app.core.next_steps import next_steps
from app.core.readiness import readiness_by_exam
from app.core.progress import progress_by
from app.core.revision_queries import revision_items
from app.core.security import get_current_user
from app.core.study_stats import study_summary
from app.core.task_queries import tasks_to_out
from app.core.timeutil import valid_date
from app.schemas.dashboard import (
    REVISION_PREVIEW,
    DashboardExam,
    DashboardOut,
    DashboardRevision,
    DashboardStudy,
    DashboardTasks,
)
from app.schemas.syllabus import make_progress
from app.schemas.tasks import MAX_TASKS_PER_DAY

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
async def get_dashboard(
    today: str = Query(description="Today in the user's time zone, YYYY-MM-DD"),
    user: dict = Depends(get_current_user),
):
    today = valid_date(today, "today")
    today_date = date.fromisoformat(today)
    db = get_db()
    uid = user["_id"]

    # --- Today's tasks ---
    docs = await db.tasks.find({"user_id": uid, "date": today}).to_list(MAX_TASKS_PER_DAY)
    items = await tasks_to_out(db, uid, docs)
    tasks = DashboardTasks(total=len(items), done=sum(1 for t in items if t.done), items=items)
    overdue_count = await db.tasks.count_documents({"user_id": uid, "done": False, "date": {"$lt": today}})

    # --- Exams: countdown + syllabus progress ---
    exams = await db.exams.find({"user_id": uid}).sort("created_at", 1).to_list()
    progress = await progress_by(db.topics, uid, "exam_id")
    readiness = await readiness_by_exam(db, user, today, [e["_id"] for e in exams])
    exam_rows = [
        DashboardExam(
            id=str(e["_id"]),
            name=e["name"],
            exam_date=e.get("exam_date"),
            days_left=(date.fromisoformat(e["exam_date"]) - today_date).days if e.get("exam_date") else None,
            progress=progress.get(e["_id"], make_progress()),
            readiness=r,
        )
        for e, r in zip(exams, readiness)
    ]

    def upcoming_first(e: DashboardExam):
        if e.days_left is not None and e.days_left >= 0:
            return (0, e.days_left, e.name)
        return (1, 0, e.name)

    exam_rows.sort(key=upcoming_first)
    # The same order for the exam documents: "what to study next" focuses on the first one.
    position = {row.id: i for i, row in enumerate(exam_rows)}
    exams.sort(key=lambda e: position[str(e["_id"])])

    # --- Topics due for revision: next_revision_at ("YYYY-MM-DD") is today or earlier ---
    # Dates are the user's own days, so "today" here is exactly the user's today.
    due_query = {"user_id": uid, "next_revision_at": {"$ne": None, "$lte": today}}
    due_count = await db.topics.count_documents(due_query)
    cursor = db.topics.find(due_query).sort([("next_revision_at", 1), ("_id", 1)]).limit(REVISION_PREVIEW)
    due_topics = await cursor.to_list(REVISION_PREVIEW)
    revision = DashboardRevision(count=due_count, items=await revision_items(db, uid, due_topics, today))

    # --- Study time (the same numbers as the Timer's Stats tab) ---
    summary = await study_summary(db, user, today_date)
    study = DashboardStudy(
        today_minutes=summary.today_minutes,
        week_minutes=summary.week_minutes,
        streak=summary.streak,
        daily=summary.daily,
        goal_minutes=summary.goal_minutes,
    )

    return DashboardOut(
        today=today,
        tasks=tasks,
        overdue_count=overdue_count,
        exams=exam_rows,
        revision=revision,
        study=study,
        next_steps=await next_steps(db, user, today, exams),
    )
