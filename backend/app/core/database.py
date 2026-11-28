from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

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
    # Current affairs: newest news day first, filtered by category / tag / linked topic.
    await db.current_affairs.create_index([("user_id", 1), ("date", -1), ("created_at", -1), ("_id", -1)])
    await db.current_affairs.create_index([("user_id", 1), ("category", 1), ("date", -1)])
    await db.current_affairs.create_index([("user_id", 1), ("tags", 1)])
    await db.current_affairs.create_index([("user_id", 1), ("linked_topic_id", 1)])
    # Mock tests: newest first, optionally for one exam; weak subjects are cleaned when a subject is deleted.
    await db.mock_tests.create_index([("user_id", 1), ("date", -1)])
    await db.mock_tests.create_index([("user_id", 1), ("exam_id", 1), ("date", -1)])
    await db.mock_tests.create_index([("user_id", 1), ("weak_subject_ids", 1)])


async def connect() -> None:
    global client
    client = AsyncMongoClient(settings.mongodb_uri)
    await create_indexes(get_db())


async def disconnect() -> None:
    if client is not None:
        await client.close()


def get_db() -> AsyncDatabase:
    assert client is not None, "Database not connected"
    return client[settings.mongodb_db]
