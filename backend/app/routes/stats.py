"""Study stats. Everything is calculated when you ask (no stored totals, no background jobs).

Days come from each session's `date` field (the user's own local day) and "today" is sent
by the browser, because the server runs on UTC.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.study_stats import calculate_streak, study_summary  # noqa: F401  (calculate_streak: used by the tests)
from app.core.timeutil import valid_date
from app.schemas.stats import NO_SUBJECT, StatsOut, StatsRange, SubjectMinutes

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=StatsOut)
async def get_stats(
    today: str = Query(description="Today in the user's time zone, YYYY-MM-DD"),
    stats_range: StatsRange = Query(default="week", alias="range", description="Period for the per-subject totals"),
    user: dict = Depends(get_current_user),
):
    today = valid_date(today, "today")
    today_date = date.fromisoformat(today)
    db = get_db()
    uid = user["_id"]

    # Today / week / total / streak / last 7 days: shared with the Dashboard (core/study_stats.py).
    summary = await study_summary(db, user, today_date)
    week_start = summary.week_start

    # --- Hours per subject, for the chosen range ---
    match: dict = {"user_id": uid}
    if stats_range == "week":
        match["date"] = {"$gte": week_start.isoformat(), "$lte": (week_start + timedelta(days=6)).isoformat()}
    elif stats_range == "30d":
        match["date"] = {"$gte": (today_date - timedelta(days=29)).isoformat(), "$lte": today}
    cursor = await db.study_sessions.aggregate(
        [{"$match": match}, {"$group": {"_id": "$subject_id", "minutes": {"$sum": "$minutes"}}}]
    )
    rows = await cursor.to_list()
    subject_ids = [r["_id"] for r in rows if r["_id"] is not None]
    names: dict = {}
    if subject_ids:
        found = await db.subjects.find({"user_id": uid, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()
        names = {s["_id"]: s["name"] for s in found}
    by_subject = [
        SubjectMinutes(
            subject_id=str(r["_id"]) if r["_id"] in names else None,
            subject_name=names.get(r["_id"], NO_SUBJECT),
            minutes=r["minutes"],
        )
        for r in rows
    ]
    # A subject that no longer exists is shown as "No subject", so merge those into one row.
    merged: dict = {}
    for item in by_subject:
        key = item.subject_id
        if key in merged:
            merged[key].minutes += item.minutes
        else:
            merged[key] = item
    by_subject = sorted(merged.values(), key=lambda s: (-s.minutes, s.subject_name))

    return StatsOut(
        today=today,
        week_start=week_start.isoformat(),
        today_minutes=summary.today_minutes,
        week_minutes=summary.week_minutes,
        total_minutes=summary.total_minutes,
        streak=summary.streak,
        daily=summary.daily,
        goal_minutes=summary.goal_minutes,
        range=stats_range,
        by_subject=by_subject,
    )
