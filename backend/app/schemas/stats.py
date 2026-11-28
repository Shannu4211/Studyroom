from typing import Literal

from pydantic import BaseModel

StatsRange = Literal["week", "30d", "all"]
NO_SUBJECT = "No subject"


class Streak(BaseModel):
    current: int  # days in a row, counting back from today (or from yesterday if today has no session yet)
    longest: int


class DayMinutes(BaseModel):
    date: str
    minutes: int


class SubjectMinutes(BaseModel):
    subject_id: str | None = None  # null = time that is not linked to a subject
    subject_name: str
    minutes: int


class StatsOut(BaseModel):
    today: str
    week_start: str  # the Monday of this week
    today_minutes: int
    week_minutes: int  # Monday to Sunday
    total_minutes: int
    streak: Streak
    daily: list[DayMinutes]  # the last 7 days, oldest first, ending today
    range: StatsRange  # the range used for by_subject
    by_subject: list[SubjectMinutes]  # most minutes first
