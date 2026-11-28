"""Study stats. Everything is calculated when you ask (no stored totals, no background jobs).

Days come from each session's `date` field (the user's own local day) and "today" is sent
by the browser, because the server runs on UTC.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.timeutil import valid_date
from app.schemas.stats import NO_SUBJECT, DayMinutes, StatsOut, StatsRange, Streak, SubjectMinutes

router = APIRouter(prefix="/api/stats", tags=["stats"])


def calculate_streak(days: set[date], today: date) -> Streak:
    """A day counts if it has at least one session.

    Current streak: the run of days that ends today. If today has no session YET, it ends
    yesterday instead, so your streak is only lost once a whole day has passed without studying.
    """
    day = today if today in days else today - timedelta(days=1)
    current = 0
    while day in days:
        current += 1
        day -= timedelta(days=1)

    longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    return Streak(current=current, longest=max(longest, current))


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

    # Minutes for every day the user ever studied (at most a few hundred rows per year).
    cursor = await db.study_sessions.aggregate(
        [{"$match": {"user_id": uid}}, {"$group": {"_id": "$date", "minutes": {"$sum": "$minutes"}}}]
    )
    per_day = {row["_id"]: row["minutes"] for row in await cursor.to_list()}

    def minutes_on(day: date) -> int:
        return per_day.get(day.isoformat(), 0)

    week_start = today_date - timedelta(days=today_date.weekday())  # Monday
    studied_days = {date.fromisoformat(d) for d, minutes in per_day.items() if minutes > 0}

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
        today_minutes=minutes_on(today_date),
        week_minutes=sum(minutes_on(week_start + timedelta(days=i)) for i in range(7)),
        total_minutes=sum(per_day.values()),
        streak=calculate_streak(studied_days, today_date),
        daily=[
            DayMinutes(date=(d := today_date - timedelta(days=offset)).isoformat(), minutes=minutes_on(d))
            for offset in range(6, -1, -1)
        ],
        range=stats_range,
        by_subject=by_subject,
    )
