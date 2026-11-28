"""Notes: rich-text notes, optionally linked to a subject or topic.

Every route needs a logged-in user and every query filters by user_id.
"""
import re
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.core.links import link_changes, resolve_topic_subject
from app.core.objectid import get_owned, parse_object_id
from app.core.security import get_current_user
from app.schemas.notes import (
    MAX_NOTES_PER_USER,
    NoteCreate,
    NoteList,
    NoteOut,
    NoteUpdate,
    make_excerpt,
    note_to_list_item,
    note_to_out,
)

router = APIRouter(prefix="/api/notes", tags=["notes"])


async def _bump_notes_count(db, user: dict, topic_oid: ObjectId | None, amount: int) -> None:
    """Keep topics.notes_count in sync."""
    if topic_oid is not None:
        await db.topics.update_one({"_id": topic_oid, "user_id": user["_id"]}, {"$inc": {"notes_count": amount}})


@router.get("", response_model=NoteList)
async def list_notes(
    q: str | None = Query(default=None, max_length=100, description="Search in title and tags"),
    tag: str | None = Query(default=None, max_length=30),
    subject_id: str | None = None,
    topic_id: str | None = None,
    pinned: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    query: dict = {"user_id": user["_id"]}
    if subject_id:
        query["subject_id"] = parse_object_id(subject_id, "Subject")
    if topic_id:
        query["topic_id"] = parse_object_id(topic_id, "Topic")
    if tag:
        query["tags"] = tag.strip().lower()
    if pinned is not None:
        query["pinned"] = pinned
    if q and q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        query["$or"] = [{"title": pattern}, {"tags": pattern}]

    db = get_db()
    total = await db.notes.count_documents(query)
    # Pinned notes first, then the most recently edited. Content is left out of the list.
    # `_id` is a tie-breaker so pages never repeat or skip a note.
    order = [("pinned", -1), ("updated_at", -1), ("_id", -1)]
    cursor = db.notes.find(query, {"content": 0}).sort(order).skip(skip).limit(limit)
    notes = await cursor.to_list(limit)
    return NoteList(items=[note_to_list_item(n) for n in notes], total=total)


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
async def create_note(data: NoteCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.notes.count_documents({"user_id": user["_id"]}) >= MAX_NOTES_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_NOTES_PER_USER} notes")
    subject_oid, topic_oid = await resolve_topic_subject(db, user, data.subject_id, data.topic_id)
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user["_id"],
        "title": data.title,
        "content": data.content,
        "excerpt": make_excerpt(data.content),
        "subject_id": subject_oid,
        "topic_id": topic_oid,
        "tags": data.tags,
        "pinned": data.pinned,
        "created_at": now,
        "updated_at": now,
    }
    result = await db.notes.insert_one(doc)
    doc["_id"] = result.inserted_id
    await _bump_notes_count(db, user, topic_oid, 1)
    return note_to_out(doc)


@router.get("/{note_id}", response_model=NoteOut)
async def get_note(note_id: str, user: dict = Depends(get_current_user)):
    return note_to_out(await get_owned(get_db().notes, note_id, user, "Note"))


@router.patch("/{note_id}", response_model=NoteOut)
async def update_note(note_id: str, data: NoteUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    note = await get_owned(db.notes, note_id, user, "Note")
    sent = data.model_dump(exclude_unset=True)

    # These fields can't be cleared with null, so ignore a null.
    changes = {k: v for k, v in sent.items() if k in ("title", "content", "tags", "pinned") and v is not None}
    if "content" in changes:
        changes["excerpt"] = make_excerpt(changes["content"])

    # Subject / topic links (null means "unlink")
    links = await link_changes(db, user, note, sent)
    if links is not None:
        changes.update(links)
        old_topic = note.get("topic_id")
        if links["topic_id"] != old_topic:
            await _bump_notes_count(db, user, old_topic, -1)
            await _bump_notes_count(db, user, links["topic_id"], 1)

    if changes:
        changes["updated_at"] = datetime.now(timezone.utc)
        await db.notes.update_one({"_id": note["_id"], "user_id": user["_id"]}, {"$set": changes})
        note.update(changes)
    return note_to_out(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(note_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    note = await get_owned(db.notes, note_id, user, "Note")
    await db.notes.delete_one({"_id": note["_id"], "user_id": user["_id"]})
    await _bump_notes_count(db, user, note.get("topic_id"), -1)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
