"""Revision planner (spaced repetition).

"Overdue", "due today" and "upcoming" are worked out when you ask, by comparing each topic's
next_revision_at with the user's today. Nothing runs in the background.
Every route needs a logged-in user and every query filters by user_id.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import get_db
from app.core.objectid import get_owned
from app.core.revision import TOTAL_REVISIONS, add_days, after_revision, schedule_when_done
from app.core.revision_queries import revision_items
from app.core.security import get_current_user
from app.core.timeutil import valid_date
from app.schemas.revisions import (
    DEFAULT_UPCOMING_DAYS,
    MAX_SCHEDULED,
    MAX_UPCOMING_DAYS,
    PostponeBody,
    RevisionList,
    RevisionResult,
    ScheduleExistingBody,
    ScheduleResult,
    TodayBody,
)

router = APIRouter(prefix="/api/revisions", tags=["revisions"])


def _unscheduled_query(user_id, exam_match: dict) -> dict:
    """Done topics with no revision date that are not fully revised (e.g. finished before Phase 6)."""
    return {
        "user_id": user_id,
        **exam_match,
        "status": "done",
        "next_revision_at": None,  # also matches topics without the field
        "$or": [{"revision_stage": {"$exists": False}}, {"revision_stage": {"$lt": TOTAL_REVISIONS}}],
    }


async def _exam_match(db, user: dict, exam_id: str | None) -> dict:
    if not exam_id:
        return {}
    exam = await get_owned(db.exams, exam_id, user, "Exam")  # another user's exam -> 404
    return {"exam_id": exam["_id"]}


@router.get("", response_model=RevisionList)
async def list_revisions(
    today: str = Query(description="Today in the user's time zone, YYYY-MM-DD"),
    days: int = Query(default=DEFAULT_UPCOMING_DAYS, ge=1, le=MAX_UPCOMING_DAYS, description="How many days ahead to show"),
    exam_id: str | None = Query(default=None, description="Only this exam's topics"),
    user: dict = Depends(get_current_user),
):
    today = valid_date(today, "today")
    db = get_db()
    uid = user["_id"]
    exam_match = await _exam_match(db, user, exam_id)
    last_day = add_days(today, days)

    # Everything due up to the end of the window. "YYYY-MM-DD" strings sort like dates.
    query = {"user_id": uid, **exam_match, "next_revision_at": {"$ne": None, "$lte": last_day}}
    cursor = db.topics.find(query).sort([("next_revision_at", 1), ("_id", 1)]).limit(MAX_SCHEDULED + 1)
    topics = await cursor.to_list(MAX_SCHEDULED + 1)
    truncated = len(topics) > MAX_SCHEDULED
    items = await revision_items(db, uid, topics[:MAX_SCHEDULED], today)

    later_count = await db.topics.count_documents({"user_id": uid, **exam_match, "next_revision_at": {"$ne": None, "$gt": last_day}})
    fully_revised = await db.topics.count_documents(
        {"user_id": uid, **exam_match, "status": "done", "revision_stage": {"$gte": TOTAL_REVISIONS}}
    )
    unscheduled = await db.topics.count_documents(_unscheduled_query(uid, exam_match))

    return RevisionList(
        today=today,
        days=days,
        overdue=[i for i in items if i.days < 0],
        due_today=[i for i in items if i.days == 0],
        upcoming=[i for i in items if i.days > 0],
        later_count=later_count,
        fully_revised=fully_revised,
        unscheduled=unscheduled,
        truncated=truncated,
    )


@router.post("/schedule-existing", response_model=ScheduleResult)
async def schedule_existing(data: ScheduleExistingBody, user: dict = Depends(get_current_user)):
    """Give every finished topic that has no revision date its first revision (tomorrow)."""
    db = get_db()
    exam_match = await _exam_match(db, user, data.exam_id)
    result = await db.topics.update_many(_unscheduled_query(user["_id"], exam_match), {"$set": schedule_when_done(data.today)})
    return ScheduleResult(scheduled=result.modified_count)


@router.post("/{topic_id}/done", response_model=RevisionResult)
async def revision_done(topic_id: str, data: TodayBody, user: dict = Depends(get_current_user)):
    """One revision of this topic is finished today: schedule the next one (or finish)."""
    db = get_db()
    topic = await get_owned(db.topics, topic_id, user, "Topic")
    if topic.get("status") != "done" or not topic.get("next_revision_at"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No revision is scheduled for this topic")

    changes = after_revision(topic.get("revision_stage", 0), data.today)
    changes["last_studied_at"] = datetime.now(timezone.utc)  # revising is studying
    await db.topics.update_one({"_id": topic["_id"], "user_id": user["_id"]}, {"$set": changes})
    return RevisionResult(
        topic_id=str(topic["_id"]),
        revision_stage=changes["revision_stage"],
        next_revision_at=changes["next_revision_at"],
        fully_revised=changes["next_revision_at"] is None,
    )


@router.post("/{topic_id}/postpone", response_model=RevisionResult)
async def postpone_revision(topic_id: str, data: PostponeBody, user: dict = Depends(get_current_user)):
    """Not today: move this revision to today + `days` (1 to 30). The stage stays the same,
    so it is still the same revision, just later."""
    db = get_db()
    topic = await get_owned(db.topics, topic_id, user, "Topic")
    if topic.get("status") != "done" or not topic.get("next_revision_at"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No revision is scheduled for this topic")
    new_due = add_days(data.today, data.days)
    await db.topics.update_one({"_id": topic["_id"], "user_id": user["_id"]}, {"$set": {"next_revision_at": new_due}})
    stage = topic.get("revision_stage", 0)
    return RevisionResult(topic_id=str(topic["_id"]), revision_stage=stage, next_revision_at=new_due, fully_revised=False)
