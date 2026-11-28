"""Current affairs: short daily news notes, sorted by the day of the news.

Every route needs a logged-in user and every query filters by user_id.
"""
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.core.objectid import get_owned, parse_object_id
from app.core.security import get_current_user
from app.core.timeutil import valid_date
from app.schemas.current_affairs import (
    MAX_ENTRIES_PER_USER,
    Category,
    CurrentAffairCreate,
    CurrentAffairList,
    CurrentAffairOut,
    CurrentAffairUpdate,
    current_affair_to_out,
)

router = APIRouter(prefix="/api/current-affairs", tags=["current affairs"])


async def _to_out(db, user_id, docs: list[dict]) -> list[CurrentAffairOut]:
    """Add the linked topic's name and its subject's name (one query each, not one per entry)."""
    topic_ids = list({d["linked_topic_id"] for d in docs if d.get("linked_topic_id")})
    topics: dict = {}
    subjects: dict = {}
    if topic_ids:
        rows = await db.topics.find({"user_id": user_id, "_id": {"$in": topic_ids}}, {"name": 1, "subject_id": 1}).to_list()
        topics = {r["_id"]: r for r in rows}
        subject_ids = list({r["subject_id"] for r in rows})
        found = await db.subjects.find({"user_id": user_id, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()
        subjects = {s["_id"]: s["name"] for s in found}
    out = []
    for d in docs:
        topic = topics.get(d.get("linked_topic_id"))
        out.append(current_affair_to_out(d, topic, subjects.get(topic["subject_id"]) if topic else None))
    return out


async def _linked_topic(db, user: dict, topic_id: str | None):
    """The topic id to store (checked: it must be this user's topic), or None."""
    if not topic_id:
        return None
    topic = await get_owned(db.topics, topic_id, user, "Topic")
    return topic["_id"]


@router.get("", response_model=CurrentAffairList)
async def list_current_affairs(
    q: str | None = Query(default=None, max_length=100, description="Search in title, summary and tags"),
    category: Category | None = None,
    tag: str | None = Query(default=None, max_length=30),
    topic_id: str | None = None,
    date_from: str | None = Query(default=None, alias="from", description="First day, YYYY-MM-DD"),
    date_to: str | None = Query(default=None, alias="to", description="Last day (included), YYYY-MM-DD"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    query: dict = {"user_id": user["_id"]}
    if category:
        query["category"] = category
    if tag:
        query["tags"] = tag.strip().lower()
    if topic_id:
        query["linked_topic_id"] = parse_object_id(topic_id, "Topic")
    first = valid_date(date_from, "from") if date_from else None
    last = valid_date(date_to, "to") if date_to else None
    if first and last and first > last:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "'from' must not be after 'to'")
    if first or last:
        query["date"] = {**({"$gte": first} if first else {}), **({"$lte": last} if last else {})}
    if q and q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}  # escaped: typed text is never a pattern
        query["$or"] = [{"title": pattern}, {"summary": pattern}, {"tags": pattern}]

    db = get_db()
    total = await db.current_affairs.count_documents(query)
    # Newest news first; entries of the same day in the order they were added (newest first).
    cursor = db.current_affairs.find(query).sort([("date", -1), ("created_at", -1), ("_id", -1)]).skip(skip).limit(limit)
    docs = await cursor.to_list(limit)
    return CurrentAffairList(items=await _to_out(db, user["_id"], docs), total=total)


@router.post("", response_model=CurrentAffairOut, status_code=status.HTTP_201_CREATED)
async def create_current_affair(data: CurrentAffairCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.current_affairs.count_documents({"user_id": user["_id"]}) >= MAX_ENTRIES_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_ENTRIES_PER_USER} entries")
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user["_id"],
        "date": data.date,
        "title": data.title,
        "summary": data.summary,
        "category": data.category,
        "tags": data.tags,
        "source_url": data.source_url,
        "linked_topic_id": await _linked_topic(db, user, data.linked_topic_id),
        "created_at": now,
        "updated_at": now,
    }
    result = await db.current_affairs.insert_one(doc)
    doc["_id"] = result.inserted_id
    return (await _to_out(db, user["_id"], [doc]))[0]


@router.patch("/{entry_id}", response_model=CurrentAffairOut)
async def update_current_affair(entry_id: str, data: CurrentAffairUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    entry = await get_owned(db.current_affairs, entry_id, user, "Entry")
    sent = data.model_dump(exclude_unset=True)

    # These can't be cleared, so a null there is ignored. source_url can be cleared, linked_topic_id unlinked.
    changes = {k: v for k, v in sent.items() if k in ("date", "title", "summary", "category", "tags") and v is not None}
    if "source_url" in sent:
        changes["source_url"] = sent["source_url"]
    if "linked_topic_id" in sent:
        changes["linked_topic_id"] = await _linked_topic(db, user, sent["linked_topic_id"])

    if changes:
        changes["updated_at"] = datetime.now(timezone.utc)
        await db.current_affairs.update_one({"_id": entry["_id"], "user_id": user["_id"]}, {"$set": changes})
        entry.update(changes)
    return (await _to_out(db, user["_id"], [entry]))[0]


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_current_affair(entry_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    entry = await get_owned(db.current_affairs, entry_id, user, "Entry")
    await db.current_affairs.delete_one({"_id": entry["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
