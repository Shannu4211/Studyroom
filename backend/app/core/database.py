from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import ConfigurationError, OperationFailure, ServerSelectionTimeoutError

from app.core.config import settings

# One client for the whole app (created at startup, closed at shutdown).
client: AsyncMongoClient | None = None


async def create_indexes(db) -> None:
    """Create every index. Safe to run again: MongoDB skips indexes that already exist.

    The tests run this too (on a fake database), so the unique indexes are tested.
    """
    # Make sure two users can't register with the same email.
    await db.users.create_index("email", unique=True)
    # Syllabus: every query filters by user_id first, so indexes start with it.
    await db.exams.create_index("user_id")
    await db.subjects.create_index([("user_id", 1), ("exam_id", 1)])
    await db.topics.create_index([("user_id", 1), ("subject_id", 1)])
    await db.topics.create_index([("user_id", 1), ("exam_id", 1)])
    # Notes: list is sorted pinned-first then newest; filters by subject / topic / tag.
    await db.notes.create_index([("user_id", 1), ("pinned", -1), ("updated_at", -1), ("_id", -1)])
    await db.notes.create_index([("user_id", 1), ("subject_id", 1)])
    await db.notes.create_index([("user_id", 1), ("topic_id", 1)])
    await db.notes.create_index([("user_id", 1), ("tags", 1)])
    # Tasks: a day or a week of tasks, and "unfinished tasks before today".
    await db.tasks.create_index([("user_id", 1), ("date", 1)])
    await db.tasks.create_index([("user_id", 1), ("done", 1), ("date", 1)])
    # Revision planner: topics by due date, and "done" topics (fully revised / not scheduled yet).
    await db.topics.create_index([("user_id", 1), ("next_revision_at", 1)])
    await db.topics.create_index([("user_id", 1), ("status", 1)])
    # Study sessions: stats group by day, the recent list is newest first.
    await db.study_sessions.create_index([("user_id", 1), ("date", 1)])
    await db.study_sessions.create_index([("user_id", 1), ("ended_at", -1)])
    # The same session can never be saved twice (two open tabs, or a retry after a slow server).
    await db.study_sessions.create_index([("user_id", 1), ("started_at", 1), ("ended_at", 1)], unique=True)
    # Resources: newest first, filtered by type / subject / topic / tag.
    await db.resources.create_index([("user_id", 1), ("created_at", -1), ("_id", -1)])
    await db.resources.create_index([("user_id", 1), ("type", 1)])
    await db.resources.create_index([("user_id", 1), ("subject_id", 1)])
    await db.resources.create_index([("user_id", 1), ("topic_id", 1)])
    await db.resources.create_index([("user_id", 1), ("tags", 1)])
    # A book saved from the exam library exists at most once per user, even if two clicks arrive together.
    # Partial: only resources that came from the library have a book_key.
    await db.resources.create_index(
        [("user_id", 1), ("book_key", 1)], unique=True, partialFilterExpression={"book_key": {"$exists": True}}
    )
    # Current affairs: newest news day first, filtered by category / tag / linked topic.
    await db.current_affairs.create_index([("user_id", 1), ("date", -1), ("created_at", -1), ("_id", -1)])
    await db.current_affairs.create_index([("user_id", 1), ("category", 1), ("date", -1)])
    await db.current_affairs.create_index([("user_id", 1), ("tags", 1)])
    await db.current_affairs.create_index([("user_id", 1), ("linked_topic_id", 1)])
    # Mock tests: newest first, optionally for one exam; weak subjects are cleaned when a subject is deleted.
    await db.mock_tests.create_index([("user_id", 1), ("date", -1)])
    await db.mock_tests.create_index([("user_id", 1), ("exam_id", 1), ("date", -1)])
    await db.mock_tests.create_index([("user_id", 1), ("weak_subject_ids", 1)])
    # PYQs: newest year first, filtered by status / subject / topic.
    await db.pyqs.create_index([("user_id", 1), ("year", -1), ("created_at", -1)])
    await db.pyqs.create_index([("user_id", 1), ("subject_id", 1)])
    await db.pyqs.create_index([("user_id", 1), ("topic_id", 1)])
    await db.pyqs.create_index([("user_id", 1), ("paper_url", 1)])  # "PYQs noted from this paper"
    # Reminders: one row per device; the scheduler looks up users with reminders on.
    await db.push_subscriptions.create_index([("user_id", 1), ("endpoint", 1)], unique=True)
    await db.users.create_index("reminder_enabled")
    # Login sessions (one per device) and password-reset links: removed by MongoDB itself once expired.
    await db.auth_sessions.create_index("user_id")
    await db.auth_sessions.create_index("expires_at", expireAfterSeconds=0)
    await db.password_resets.create_index("token_hash", unique=True)
    await db.password_resets.create_index("expires_at", expireAfterSeconds=0)


async def connect() -> None:
    """Connect to MongoDB and create the indexes. If that fails, stop with a message that says
    what to check (instead of a very long traceback). The message never contains the address
    itself, because it holds the database password."""
    global client
    try:
        # Wait at most 10 seconds for Atlas, so a wrong setting fails fast.
        client = AsyncMongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=10_000)
        await create_indexes(get_db())
    except ConfigurationError as exc:  # includes InvalidURI
        raise RuntimeError(
            "MONGODB_URI is not a valid MongoDB address. It must be ONE line, without quotes and "
            "without < > brackets, and special characters in the password must be URL-encoded."
        ) from exc
    except ServerSelectionTimeoutError as exc:
        raise RuntimeError(
            "Cannot reach MongoDB. In Atlas, open Network Access and allow 0.0.0.0/0 "
            "(Render has no fixed IP), and check the host name in MONGODB_URI."
        ) from exc
    except OperationFailure as exc:
        if exc.code in (13, 18, 8000) or "auth" in str(exc).lower():
            raise RuntimeError(
                "MongoDB refused the login: the username or password in MONGODB_URI is wrong. "
                "In Atlas, open Database Access, set a new password for the user "
                "(letters and digits only are safest) and put it in MONGODB_URI."
            ) from exc
        raise


async def disconnect() -> None:
    if client is not None:
        await client.close()


def get_db() -> AsyncDatabase:
    assert client is not None, "Database not connected"
    return client[settings.mongodb_db]
