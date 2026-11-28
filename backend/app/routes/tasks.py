"""Daily planner tasks.

Every route needs a logged-in user and every query filters by user_id.
Dates are plain "YYYY-MM-DD" strings. The browser tells us what "today" is,
because the server runs on UTC and that is 5.5 hours behind India.
"""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.core.objectid import get_owned
from app.core.security import get_current_user
from app.core.task_queries import tasks_to_out
from app.core.timeutil import valid_date
from app.schemas.tasks import (
    MAX_OVERDUE,
    MAX_RANGE_DAYS,
    MAX_TASKS_PER_DAY,
    MAX_TASKS_PER_USER,
    MoveRequest,
    MoveResult,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    task_to_out,
)

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


async def _check_day_has_room(db, user: dict, day: str, adding: int = 1) -> None:
    if await db.tasks.count_documents({"user_id": user["_id"], "date": day}) + adding > MAX_TASKS_PER_DAY:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"A day can have at most {MAX_TASKS_PER_DAY} tasks")


@router.get("", response_model=list[TaskOut])
async def list_tasks(
    date_from: str = Query(alias="from", description="First day, YYYY-MM-DD"),
    date_to: str = Query(alias="to", description="Last day (included), YYYY-MM-DD"),
    user: dict = Depends(get_current_user),
):
    first, last = valid_date(date_from, "from"), valid_date(date_to, "to")
    days = (date.fromisoformat(last) - date.fromisoformat(first)).days
    if days < 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "'from' must not be after 'to'")
    if days >= MAX_RANGE_DAYS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can ask for at most {MAX_RANGE_DAYS} days at a time")

    db = get_db()
    query = {"user_id": user["_id"], "date": {"$gte": first, "$lte": last}}
    docs = await db.tasks.find(query).to_list(MAX_RANGE_DAYS * MAX_TASKS_PER_DAY)
    return await tasks_to_out(db, user["_id"], docs)


@router.get("/overdue", response_model=list[TaskOut])
async def list_overdue(today: str = Query(description="Today in the user's time zone, YYYY-MM-DD"), user: dict = Depends(get_current_user)):
    """Unfinished tasks from before today (oldest first)."""
    today = valid_date(today, "today")
    db = get_db()
    query = {"user_id": user["_id"], "done": False, "date": {"$lt": today}}
    docs = await db.tasks.find(query).sort([("date", 1), ("created_at", 1)]).limit(MAX_OVERDUE).to_list(MAX_OVERDUE)
    return await tasks_to_out(db, user["_id"], docs)


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(data: TaskCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.tasks.count_documents({"user_id": user["_id"]}) >= MAX_TASKS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_TASKS_PER_USER} tasks")
    await _check_day_has_room(db, user, data.date)
    topic = await get_owned(db.topics, data.topic_id, user, "Topic") if data.topic_id else None
    doc = {
        "user_id": user["_id"],
        "title": data.title,
        "date": data.date,
        "done": False,
        "priority": data.priority,
        "topic_id": topic["_id"] if topic else None,
        "created_at": datetime.now(timezone.utc),
    }
    result = await db.tasks.insert_one(doc)
    doc["_id"] = result.inserted_id
    return task_to_out(doc, topic["name"] if topic else None)


@router.post("/move-unfinished", response_model=MoveResult)
async def move_unfinished(data: MoveRequest, user: dict = Depends(get_current_user)):
    """Move all unfinished tasks dated on or before `up_to_date` to `to_date`.

    Today -> tomorrow:     up_to_date = today,     to_date = tomorrow
    Overdue -> today:      up_to_date = yesterday, to_date = today
    """
    db = get_db()
    query = {"user_id": user["_id"], "done": False, "date": {"$lte": data.up_to_date}}
    count = await db.tasks.count_documents(query)
    if count == 0:
        return MoveResult(moved=0)
    await _check_day_has_room(db, user, data.to_date, adding=count)
    result = await db.tasks.update_many(query, {"$set": {"date": data.to_date}})
    return MoveResult(moved=result.modified_count)


@router.patch("/{task_id}", response_model=TaskOut)
async def update_task(task_id: str, data: TaskUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    task = await get_owned(db.tasks, task_id, user, "Task")
    sent = data.model_dump(exclude_unset=True)

    # These fields can't be cleared with null, so a null is ignored.
    changes = {k: v for k, v in sent.items() if k in ("title", "date", "done", "priority") and v is not None}
    if "date" in changes and changes["date"] != task["date"]:
        await _check_day_has_room(db, user, changes["date"])
    if "topic_id" in sent:  # null means "unlink"
        topic = await get_owned(db.topics, sent["topic_id"], user, "Topic") if sent["topic_id"] else None
        changes["topic_id"] = topic["_id"] if topic else None

    if changes:
        await db.tasks.update_one({"_id": task["_id"], "user_id": user["_id"]}, {"$set": changes})
        task.update(changes)
    return (await tasks_to_out(db, user["_id"], [task]))[0]


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    task = await get_owned(db.tasks, task_id, user, "Task")
    await db.tasks.delete_one({"_id": task["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
