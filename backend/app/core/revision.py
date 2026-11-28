"""Spaced repetition rules, as plain functions (no database), so they are easy to test.

A topic marked "done" comes back for revision after 1 day. Each revision you finish
schedules the next one: 7 days later, then 30, then 90. After the 4th revision the topic
is "fully revised". The days count from the day you actually revised.

On a topic:
  revision_stage    revisions finished so far: 0, 1, 2, 3 or 4 (missing = 0)
  next_revision_at  the day the next revision is due, "YYYY-MM-DD" in the user's own time zone,
                    or None (not done yet, or fully revised)
"""
from datetime import date, datetime, timedelta, timezone

INTERVALS = (1, 7, 30, 90)  # days until revision 1, 2, 3 and 4
TOTAL_REVISIONS = len(INTERVALS)


def add_days(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def days_between(first: str, second: str) -> int:
    """Whole days from `first` to `second` (negative if `second` is earlier)."""
    return (date.fromisoformat(second) - date.fromisoformat(first)).days


def utc_today() -> str:
    """Only a fallback for old clients. The browser normally sends its own "today"."""
    return datetime.now(timezone.utc).date().isoformat()


def schedule_when_done(today: str) -> dict:
    """The topic was just marked done: start again from the first revision, tomorrow."""
    return {"revision_stage": 0, "next_revision_at": add_days(today, INTERVALS[0])}


def clear_schedule() -> dict:
    """The topic is no longer done: no revisions until it is done again."""
    return {"revision_stage": 0, "next_revision_at": None}


def after_revision(stage: int, today: str) -> dict:
    """One revision was finished today. `stage` = revisions finished BEFORE this one."""
    finished = min(stage, TOTAL_REVISIONS - 1) + 1
    if finished >= TOTAL_REVISIONS:
        return {"revision_stage": TOTAL_REVISIONS, "next_revision_at": None}
    return {"revision_stage": finished, "next_revision_at": add_days(today, INTERVALS[finished])}


def as_date_str(value) -> str | None:
    """Read next_revision_at safely. It is a "YYYY-MM-DD" string. (A date-time from before
    Phase 6 is turned into its date, so old data can never break a response.)"""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, str):
        return value
    return None
