"""Study-time numbers shared by the Stats tab (/api/stats) and the Dashboard (/api/dashboard).

Keeping them in one place means the two pages can never show different numbers.
Days come from each session's `date` field (the user's own local day); "today" is sent by the browser.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from app.schemas.stats import DayMinutes, Streak


@dataclass
class StudySummary:
    week_start: date  # the Monday of this week
    today_minutes: int
    week_minutes: int  # Monday to Sunday
    total_minutes: int
    streak: Streak
    daily: list[DayMinutes]  # the last 7 days, oldest first, ending today
    goal_minutes: int = 0  # the user's daily goal (0 = none)


async def minutes_per_day(db, user_id) -> dict[str, int]:
    """{"YYYY-MM-DD": minutes} for every day the user ever studied (a few hundred rows per year)."""
    cursor = await db.study_sessions.aggregate(
        [{"$match": {"user_id": user_id}}, {"$group": {"_id": "$date", "minutes": {"$sum": "$minutes"}}}]
    )
    return {row["_id"]: row["minutes"] for row in await cursor.to_list()}


def calculate_streak(days: set[date], today: date) -> Streak:
    """`days` are the days that count (see summarize: with a daily goal, only goal days count).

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


def summarize(per_day: dict[str, int], today: date, goal_minutes: int = 0) -> StudySummary:
    """Today, this week, all time, the streak and the last 7 days, from the per-day minutes.

    Streak: without a daily goal, any day with study counts. With a goal, only days where the
    goal was reached count (so the streak means "days in a row I hit my goal").
    """

    def minutes_on(day: date) -> int:
        return per_day.get(day.isoformat(), 0)

    week_start = today - timedelta(days=today.weekday())  # Monday
    needed = max(goal_minutes, 1)
    studied_days = {date.fromisoformat(d) for d, minutes in per_day.items() if minutes >= needed}
    return StudySummary(
        week_start=week_start,
        today_minutes=minutes_on(today),
        week_minutes=sum(minutes_on(week_start + timedelta(days=i)) for i in range(7)),
        total_minutes=sum(per_day.values()),
        streak=calculate_streak(studied_days, today),
        daily=[
            DayMinutes(date=(d := today - timedelta(days=offset)).isoformat(), minutes=minutes_on(d))
            for offset in range(6, -1, -1)
        ],
        goal_minutes=goal_minutes,
    )


async def study_summary(db, user: dict, today: date) -> StudySummary:
    """`user` is the logged-in user document (its daily goal decides which days count for the streak)."""
    return summarize(await minutes_per_day(db, user["_id"]), today, user.get("daily_goal_minutes", 0))
