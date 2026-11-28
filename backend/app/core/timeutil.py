from datetime import date, datetime, timezone

from fastapi import HTTPException, status


def as_utc(dt: datetime | None) -> datetime | None:
    """MongoDB gives back datetimes without a time zone. We always store UTC,
    so mark them as UTC. The API then sends '...Z' and the browser shows the right local time."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def check_date_str(value: str | None) -> str | None:
    """Date-only fields (exam date, task date) are plain 'YYYY-MM-DD' strings.

    Returns the value if it is valid, otherwise raises ValueError.
    """
    if value is None:
        return None
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError("Date must look like YYYY-MM-DD")
    if len(value) != 10:  # Python 3.11+ also accepts e.g. "20270526"; we don't
        raise ValueError("Date must look like YYYY-MM-DD")
    return value


def valid_date(value: str, name: str) -> str:
    """Check a date in a URL query (?today=...). A bad date gives a clear 422."""
    try:
        return check_date_str(value)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"{name} must look like YYYY-MM-DD")
