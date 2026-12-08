"""Search across everything (update #9): topics, notes, resources, current affairs, tasks and mock tests.

Every query filters by user_id. The typed text is escaped, so it is never treated as a pattern.
"""
import re

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.database import get_db
from app.core.security import get_current_user

router = APIRouter(prefix="/api/search", tags=["search"])

PER_TYPE = 5  # results shown per kind of item


class SearchHit(BaseModel):
    id: str
    title: str
    detail: str | None = None  # a short line under the title
    exam_id: str | None = None  # topics: to open the right exam page
    date: str | None = None  # tasks and current affairs
    url: str | None = None  # resources: the saved link


class SearchResults(BaseModel):
    query: str
    topics: list[SearchHit]
    notes: list[SearchHit]
    resources: list[SearchHit]
    current_affairs: list[SearchHit]
    tasks: list[SearchHit]
    mock_tests: list[SearchHit]
    total: int


@router.get("", response_model=SearchResults)
async def search(
    q: str = Query(min_length=2, max_length=100, description="What to look for (at least 2 characters)"),
    user: dict = Depends(get_current_user),
):
    db = get_db()
    uid = user["_id"]
    text = q.strip()
    pattern = {"$regex": re.escape(text), "$options": "i"}

    async def find(collection, fields: list[str], sort: list, projection: dict | None = None):
        query = {"user_id": uid, "$or": [{f: pattern} for f in fields]}
        return await collection.find(query, projection).sort(sort).limit(PER_TYPE).to_list(PER_TYPE)

    topics = await find(db.topics, ["name"], [("name", 1)])
    subject_ids = list({t["subject_id"] for t in topics})
    subjects = {}
    if subject_ids:
        rows = await db.subjects.find({"user_id": uid, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()
        subjects = {r["_id"]: r["name"] for r in rows}

    notes = await find(db.notes, ["title", "tags", "excerpt"], [("updated_at", -1)], {"content": 0})
    resources = await find(db.resources, ["title", "note", "tags"], [("created_at", -1)])
    affairs = await find(db.current_affairs, ["title", "summary", "tags"], [("date", -1)])
    tasks = await find(db.tasks, ["title"], [("date", -1)])
    tests = await find(db.mock_tests, ["name", "notes"], [("date", -1)])

    result = SearchResults(
        query=text,
        topics=[
            SearchHit(id=str(t["_id"]), title=t["name"], detail=subjects.get(t["subject_id"]), exam_id=str(t["exam_id"]))
            for t in topics
        ],
        notes=[SearchHit(id=str(n["_id"]), title=n["title"], detail=(n.get("excerpt") or "")[:120] or None) for n in notes],
        resources=[SearchHit(id=str(r["_id"]), title=r["title"], detail=r.get("note"), url=r.get("url")) for r in resources],
        current_affairs=[
            SearchHit(id=str(a["_id"]), title=a["title"], detail=(a.get("summary") or "")[:120] or None, date=a["date"])
            for a in affairs
        ],
        tasks=[SearchHit(id=str(t["_id"]), title=t["title"], date=t["date"]) for t in tasks],
        mock_tests=[SearchHit(id=str(m["_id"]), title=m["name"], date=m["date"]) for m in tests],
        total=0,
    )
    result.total = sum(len(getattr(result, k)) for k in ("topics", "notes", "resources", "current_affairs", "tasks", "mock_tests"))
    return result
