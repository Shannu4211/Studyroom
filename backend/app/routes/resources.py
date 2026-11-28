"""Resource library: links to PDFs, videos, websites and books (links only, never files).

Every route needs a logged-in user and every query filters by user_id.
"""
import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.core.links import link_changes, resolve_topic_subject
from app.core.names import topic_and_subject_names
from app.core.objectid import get_owned, parse_object_id
from app.core.security import get_current_user
from app.schemas.resources import (
    MAX_RESOURCES_PER_USER,
    NEED_LINK,
    ResourceCreate,
    ResourceList,
    ResourceOut,
    ResourceType,
    ResourceUpdate,
    resource_to_out,
)

router = APIRouter(prefix="/api/resources", tags=["resources"])


async def _to_out(db, user_id, docs: list[dict]) -> list[ResourceOut]:
    topics, subjects = await topic_and_subject_names(db, user_id, docs)
    return [resource_to_out(d, topics.get(d.get("topic_id")), subjects.get(d.get("subject_id"))) for d in docs]


@router.get("", response_model=ResourceList)
async def list_resources(
    q: str | None = Query(default=None, max_length=100, description="Search in title, note and tags"),
    type: ResourceType | None = None,
    tag: str | None = Query(default=None, max_length=30),
    subject_id: str | None = None,
    topic_id: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    query: dict = {"user_id": user["_id"]}
    if type:
        query["type"] = type
    if tag:
        query["tags"] = tag.strip().lower()
    if subject_id:
        query["subject_id"] = parse_object_id(subject_id, "Subject")
    if topic_id:
        query["topic_id"] = parse_object_id(topic_id, "Topic")
    if q and q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}  # escaped: typed text is never a pattern
        query["$or"] = [{"title": pattern}, {"note": pattern}, {"tags": pattern}]

    db = get_db()
    total = await db.resources.count_documents(query)
    cursor = db.resources.find(query).sort([("created_at", -1), ("_id", -1)]).skip(skip).limit(limit)
    docs = await cursor.to_list(limit)
    return ResourceList(items=await _to_out(db, user["_id"], docs), total=total)


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
async def create_resource(data: ResourceCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.resources.count_documents({"user_id": user["_id"]}) >= MAX_RESOURCES_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_RESOURCES_PER_USER} resources")
    subject_oid, topic_oid = await resolve_topic_subject(db, user, data.subject_id, data.topic_id)
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user["_id"],
        "title": data.title,
        "url": data.url,
        "type": data.type,
        "note": data.note,
        "subject_id": subject_oid,
        "topic_id": topic_oid,
        "tags": data.tags,
        "created_at": now,
        "updated_at": now,
    }
    result = await db.resources.insert_one(doc)
    doc["_id"] = result.inserted_id
    return (await _to_out(db, user["_id"], [doc]))[0]


@router.patch("/{resource_id}", response_model=ResourceOut)
async def update_resource(resource_id: str, data: ResourceUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    resource = await get_owned(db.resources, resource_id, user, "Resource")
    sent = data.model_dump(exclude_unset=True)

    # title, type and tags can't be cleared, so a null there is ignored. url and note can be cleared.
    changes = {k: v for k, v in sent.items() if k in ("title", "type", "tags") and v is not None}
    for field in ("url", "note"):
        if field in sent:
            changes[field] = sent[field]

    # Only a book may be without a link, after this change too.
    final_type = changes.get("type", resource.get("type"))
    final_url = changes["url"] if "url" in changes else resource.get("url")
    if final_url is None and final_type != "book":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, NEED_LINK)

    links = await link_changes(db, user, resource, sent)
    if links is not None:
        changes.update(links)

    if changes:
        changes["updated_at"] = datetime.now(timezone.utc)
        await db.resources.update_one({"_id": resource["_id"], "user_id": user["_id"]}, {"$set": changes})
        resource.update(changes)
    return (await _to_out(db, user["_id"], [resource]))[0]


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(resource_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    resource = await get_owned(db.resources, resource_id, user, "Resource")
    await db.resources.delete_one({"_id": resource["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
