"""Study sessions: one row for every finished (or stopped) focus session of the timer.

Every route needs a logged-in user and every query filters by user_id.
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo.errors import DuplicateKeyError

from app.core.database import get_db
from app.core.links import resolve_topic_subject
from app.core.names import topic_and_subject_names
from app.core.objectid import get_owned
from app.core.security import get_current_user
from app.schemas.sessions import (
    MAX_SESSIONS_PER_USER,
    SessionCreate,
    SessionList,
    SessionOut,
    session_to_out,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

CLOCK_SKEW = timedelta(minutes=5)  # a phone's clock can be a little ahead of the server's


async def _to_out(db, user_id, docs: list[dict]) -> list[SessionOut]:
    topics, subjects = await topic_and_subject_names(db, user_id, docs)
    return [session_to_out(d, topics.get(d.get("topic_id")), subjects.get(d.get("subject_id"))) for d in docs]


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(data: SessionCreate, response: Response, user: dict = Depends(get_current_user)):
    """Save a session. Sending the same session again (same start and end) is safe:
    you get the saved one back with status 200 and nothing is added twice."""
    db = get_db()
    if data.ended_at > datetime.now(timezone.utc) + CLOCK_SKEW:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "ended_at is in the future")
    if await db.study_sessions.count_documents({"user_id": user["_id"]}) >= MAX_SESSIONS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_SESSIONS_PER_USER} sessions")

    subject_oid, topic_oid = await resolve_topic_subject(db, user, data.subject_id, data.topic_id)
    doc = {
        "user_id": user["_id"],
        "topic_id": topic_oid,
        "subject_id": subject_oid,
        "minutes": data.minutes,
        "started_at": data.started_at,
        "ended_at": data.ended_at,
        "date": data.date,
    }
    try:
        result = await db.study_sessions.insert_one(doc)
    except DuplicateKeyError:
        existing = await db.study_sessions.find_one(
            {"user_id": user["_id"], "started_at": data.started_at, "ended_at": data.ended_at}
        )
        response.status_code = status.HTTP_200_OK
        return (await _to_out(db, user["_id"], [existing]))[0]

    doc["_id"] = result.inserted_id
    if topic_oid is not None:
        # The topic was studied. Only move `last_studied_at` forward: an older session that
        # arrives late (saved after being offline) must not move it back.
        await db.topics.update_one(
            {
                "_id": topic_oid,
                "user_id": user["_id"],
                "$or": [{"last_studied_at": None}, {"last_studied_at": {"$lt": data.ended_at}}],
            },
            {"$set": {"last_studied_at": data.ended_at}},
        )
    return (await _to_out(db, user["_id"], [doc]))[0]


@router.get("", response_model=SessionList)
async def list_sessions(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    """Recent sessions, newest first."""
    db = get_db()
    query = {"user_id": user["_id"]}
    total = await db.study_sessions.count_documents(query)
    cursor = db.study_sessions.find(query).sort([("ended_at", -1), ("_id", -1)]).skip(skip).limit(limit)
    docs = await cursor.to_list(limit)
    return SessionList(items=await _to_out(db, user["_id"], docs), total=total)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    session = await get_owned(db.study_sessions, session_id, user, "Session")
    await db.study_sessions.delete_one({"_id": session["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
