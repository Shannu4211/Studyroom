"""Every collection that holds a user's own data (each document has a `user_id`).

Used by "Download my data" (export) and "Delete my account". When a new feature adds a
collection, add it here, and both features include it automatically.
"""
from datetime import datetime

from bson import ObjectId

from app.core.timeutil import as_utc

USER_COLLECTIONS = [
    "exams",
    "subjects",
    "topics",
    "notes",
    "tasks",
    "study_sessions",
    "resources",
    "current_affairs",
    "mock_tests",
    "pyqs",
]

# Also removed when an account is deleted, but NOT exported (device and login records, not study data).
PRIVATE_COLLECTIONS = ["push_subscriptions", "auth_sessions", "password_resets"]

PROFILE_FIELDS = ("name", "email", "target_exam", "daily_goal_minutes", "created_at")


def plain(value):
    """Turn MongoDB values into plain JSON values: ids become strings, dates become ISO text."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return as_utc(value).isoformat()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value
