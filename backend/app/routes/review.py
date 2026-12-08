"""Weekly review (update #12): one page that sums up a week (Monday to Sunday).

Everything is calculated when you ask. Every query filters by user_id.
Days use the user's own dates (sent by the browser). "Topics finished" and "notes written" use the
server's UTC clock, so a late-night (Indian time) entry may count for the next day.
"""
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.study_stats import minutes_per_day
from app.core.timeutil import valid_date
from app.schemas.mock_tests import score_percent
from app.schemas.stats import DayMinutes

router = APIRouter(prefix="/api/review", tags=["review"])


class WeekReview(BaseModel):
    week_start: str  # Monday
    week_end: str  # Sunday
    study_minutes: int
    study_minutes_previous_week: int
    daily: list[DayMinutes]  # Monday to Sunday
    days_studied: int
    goal_minutes: int  # the daily goal (0 = none)
    days_goal_met: int
    tasks_total: int
    tasks_done: int
    topics_finished: int  # topics marked done this week
    revisions_overdue: int  # revisions waiting from before today
    revisions_due_this_week: int
    mock_tests: int
    mock_average_percent: float | None = None
    mock_average_previous_week: float | None = None
    notes_written: int
    current_affairs_added: int
    pyqs_added: int


def _utc_range(first: date, last: date) -> dict:
    start = datetime.combine(first, time.min, tzinfo=timezone.utc)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return {"$gte": start, "$lt": end}


async def _mock_average(db, uid, first: date, last: date) -> tuple[int, float | None]:
    tests = await db.mock_tests.find(
        {"user_id": uid, "date": {"$gte": first.isoformat(), "$lte": last.isoformat()}},
        {"scored_marks": 1, "total_marks": 1},
    ).to_list()
    if not tests:
        return 0, None
    return len(tests), round(sum(score_percent(t) for t in tests) / len(tests), 1)


@router.get("/week", response_model=WeekReview)
async def week_review(
    today: str = Query(description="Today in the user's time zone, YYYY-MM-DD"),
    day: str | None = Query(default=None, alias="date", description="Any day of the week to review (default: this week)"),
    user: dict = Depends(get_current_user),
):
    today = valid_date(today, "today")
    chosen = date.fromisoformat(valid_date(day, "date") if day else today)
    monday = chosen - timedelta(days=chosen.weekday())
    sunday = monday + timedelta(days=6)
    first, last = monday.isoformat(), sunday.isoformat()
    db = get_db()
    uid = user["_id"]
    goal = user.get("daily_goal_minutes", 0)

    per_day = await minutes_per_day(db, uid)
    days = [monday + timedelta(days=i) for i in range(7)]
    daily = [DayMinutes(date=d.isoformat(), minutes=per_day.get(d.isoformat(), 0)) for d in days]
    previous = sum(per_day.get((monday - timedelta(days=7 - i)).isoformat(), 0) for i in range(7))

    in_week = {"$gte": first, "$lte": last}
    mock_count, mock_avg = await _mock_average(db, uid, monday, sunday)
    _, mock_prev = await _mock_average(db, uid, monday - timedelta(days=7), monday - timedelta(days=1))
    utc_week = _utc_range(monday, sunday)

    return WeekReview(
        week_start=first,
        week_end=last,
        study_minutes=sum(d.minutes for d in daily),
        study_minutes_previous_week=previous,
        daily=daily,
        days_studied=sum(1 for d in daily if d.minutes > 0),
        goal_minutes=goal,
        days_goal_met=sum(1 for d in daily if goal and d.minutes >= goal),
        tasks_total=await db.tasks.count_documents({"user_id": uid, "date": in_week}),
        tasks_done=await db.tasks.count_documents({"user_id": uid, "date": in_week, "done": True}),
        topics_finished=await db.topics.count_documents({"user_id": uid, "status": "done", "last_studied_at": utc_week}),
        revisions_overdue=await db.topics.count_documents({"user_id": uid, "next_revision_at": {"$ne": None, "$lt": today}}),
        revisions_due_this_week=await db.topics.count_documents({"user_id": uid, "next_revision_at": {"$ne": None, **in_week}}),
        mock_tests=mock_count,
        mock_average_percent=mock_avg,
        mock_average_previous_week=mock_prev,
        notes_written=await db.notes.count_documents({"user_id": uid, "created_at": utc_week}),
        current_affairs_added=await db.current_affairs.count_documents({"user_id": uid, "date": in_week}),
        pyqs_added=await db.pyqs.count_documents({"user_id": uid, "created_at": utc_week}),
    )
