"""Exam library: browse ready-made syllabi and copy one into your own exams.

The library itself is the same for everyone (read from app/catalog/*.json). What a user adds
becomes their own exam, with subjects and topics exactly like ones added by hand.
Every route needs a logged-in user, and every database query filters by user_id.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from pymongo.errors import DuplicateKeyError

from app.core.catalog import CATEGORY_LABELS, Book, CatalogExam, Material, PastPaper, PatternChange, Stage, get_catalog
from app.core.database import get_db
from app.core.links import resolve_topic_subject
from app.core.tags import MAX_TAGS
from app.core.security import get_current_user
from app.core.timeutil import check_date_str
from app.routes.syllabus import MAX_EXAMS_PER_USER
from app.routes.syllabus_tools import _new_topic
from app.schemas.resources import MAX_NOTE_CHARS, MAX_RESOURCES_PER_USER
from app.schemas.syllabus import ExamOut, Name, exam_to_out, make_progress

router = APIRouter(prefix="/api/catalog", tags=["exam library"])


class CatalogSummary(BaseModel):
    """One exam in the library list (without the full syllabus)."""

    id: str
    name: str
    short_name: str
    category: str
    category_label: str
    conducting_body: str
    description: str
    subject_count: int
    topic_count: int
    last_verified: str
    version: int
    added_exam_id: str | None = None  # your exam made from this one, if you added it


class CatalogSubjectOut(BaseModel):
    name: str
    stage: str | None = None
    topics: list[str]
    materials: list[Material] = []  # free official study links, each for one topic
    # Suggested priorities (other topics are Medium; both empty = no suggestions for this subject)
    high_priority: list[str] = []
    low_priority: list[str] = []


class BookOut(Book):
    saved: bool = False  # already in your Resources


class PastPaperOut(PastPaper):
    # From the paper in the exam pattern, so "Log my score" can fill them in. (The CURRENT pattern:
    # an old paper may have had different marks, so the form lets you change them.)
    total_marks: int | None = None
    total_questions: int | None = None
    duration_min: int | None = None


class CatalogDetail(CatalogSummary):
    eligibility: str
    official_url: str
    syllabus_url: str | None = None
    source_note: str | None = None
    stages: list[Stage]
    subjects: list[CatalogSubjectOut]
    books: list[BookOut]  # recommended books: beginner, intermediate and experienced levels
    pattern_history: list[PatternChange] = []  # newest first
    past_papers: list[PastPaperOut] = []  # official copies only; newest first


class AddBody(BaseModel):
    name: Name | None = None  # default: the exam's short name, e.g. "SSC CGL"
    exam_date: str | None = None

    @field_validator("exam_date")
    @classmethod
    def _validate_date(cls, v):
        return check_date_str(v)


def _summary(exam: CatalogExam, added: dict[str, str]) -> dict:
    return {
        "id": exam.id,
        "name": exam.name,
        "short_name": exam.short_name,
        "category": exam.category,
        "category_label": CATEGORY_LABELS[exam.category],
        "conducting_body": exam.conducting_body,
        "description": exam.description,
        "subject_count": len(exam.subjects),
        "topic_count": exam.topic_count,
        "last_verified": exam.last_verified,
        "version": exam.version,
        "added_exam_id": added.get(exam.id),
    }


async def _added_exams(user: dict) -> dict[str, str]:
    """{library id: id of the user's exam made from it}. The oldest one wins if added twice."""
    exams = await (
        get_db().exams.find({"user_id": user["_id"], "catalog_id": {"$ne": None}}, {"catalog_id": 1})
        .sort("created_at", 1)
        .to_list(MAX_EXAMS_PER_USER)
    )
    added: dict[str, str] = {}
    for e in exams:
        added.setdefault(e["catalog_id"], str(e["_id"]))
    return added


def _find(catalog_id: str) -> CatalogExam:
    exam = get_catalog().get(catalog_id)
    if exam is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exam not found in the library")
    return exam


def _past_papers_out(exam: CatalogExam) -> list[dict]:
    """Past papers, newest first, each with its marks / questions / time from the exam pattern."""
    papers = {(st.name, pp.name): pp for st in exam.stages for pp in st.papers}
    out = []
    for p in sorted(exam.past_papers, key=lambda p: -p.year):  # sorted() keeps the file order within a year
        info = papers.get((p.stage, p.paper))
        out.append(
            {
                **p.model_dump(),
                "total_marks": info.marks if info else None,
                "total_questions": info.questions if info else None,
                "duration_min": info.duration_min if info else None,
            }
        )
    return out


async def _books_out(user: dict, exam: CatalogExam) -> list[dict]:
    """The exam's books, each marked `saved` if it's already in the user's Resources."""
    keys = [b.key for b in exam.books]
    found = await get_db().resources.find({"user_id": user["_id"], "book_key": {"$in": keys}}, {"book_key": 1}).to_list(len(keys))
    saved = {r["book_key"] for r in found}
    return [{**b.model_dump(), "saved": b.key in saved} for b in exam.books]


@router.get("/exams", response_model=list[CatalogSummary])
async def list_library(user: dict = Depends(get_current_user)):
    added = await _added_exams(user)
    return [_summary(e, added) for e in get_catalog().values()]


@router.get("/exams/{catalog_id}", response_model=CatalogDetail)
async def library_exam(catalog_id: str, user: dict = Depends(get_current_user)):
    exam = _find(catalog_id)
    added = await _added_exams(user)
    return {
        **_summary(exam, added),
        "eligibility": exam.eligibility,
        "official_url": exam.official_url,
        "syllabus_url": exam.syllabus_url,
        "source_note": exam.source_note,
        "stages": exam.stages,
        "subjects": [s.model_dump() for s in exam.subjects],
        "books": await _books_out(user, exam),
        "pattern_history": sorted(exam.pattern_history, key=lambda c: -c.year),
        "past_papers": _past_papers_out(exam),
    }


@router.post("/exams/{catalog_id}/add", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
async def add_to_my_exams(catalog_id: str, data: AddBody, user: dict = Depends(get_current_user)):
    """Copy a library exam into your exams: every subject and topic, all "not started".
    Adding the same exam twice is allowed (e.g. one for this year's attempt, one for next year's)."""
    source = _find(catalog_id)
    db = get_db()
    uid = user["_id"]
    if await db.exams.count_documents({"user_id": uid}) >= MAX_EXAMS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_EXAMS_PER_USER} exams")

    exam = {
        "user_id": uid,
        "name": data.name or source.short_name,
        "exam_date": data.exam_date,
        "created_at": datetime.now(timezone.utc),
        # Remember where it came from, so the app can link back and spot a newer library version.
        "catalog_id": source.id,
        "catalog_version": source.version,
    }
    exam["_id"] = (await db.exams.insert_one(exam)).inserted_id

    for order, s in enumerate(source.subjects):
        subject = {"user_id": uid, "exam_id": exam["_id"], "name": s.name, "order": order}
        subject["_id"] = (await db.subjects.insert_one(subject)).inserted_id
        await db.topics.insert_many(
            [_new_topic(uid, exam["_id"], subject["_id"], name, i) for i, name in enumerate(s.topics)]
        )
    return exam_to_out(exam, make_progress(source.topic_count, 0))


class SaveBookBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)  # the book's title, exactly as in the library
    subject_id: str | None = None  # optional: link the resource to one of your subjects


class SaveBookResult(BaseModel):
    resource_id: str
    created: bool  # False = it was already in your Resources, nothing new was stored


@router.post("/exams/{catalog_id}/books/save", response_model=SaveBookResult)
async def save_book(catalog_id: str, data: SaveBookBody, user: dict = Depends(get_current_user)):
    """Save a recommended book to your Resources, at most once per book.

    The same book recommended by two exams (e.g. Lucent's GK for SSC CGL and RRB NTPC) stays ONE
    resource: saving it again only adds the second exam's tag. A unique index (user_id, book_key)
    makes this hold even when two clicks arrive at the same moment.
    """
    exam = _find(catalog_id)
    book = next((b for b in exam.books if b.title == data.title), None)
    if book is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Book not found for this exam")
    db = get_db()
    uid = user["_id"]
    exam_tag = exam.short_name.lower()[:30]

    async def already_saved(existing: dict) -> SaveBookResult:
        tags = existing.get("tags", [])
        if exam_tag not in tags and len(tags) < MAX_TAGS:
            await db.resources.update_one({"_id": existing["_id"], "user_id": uid}, {"$addToSet": {"tags": exam_tag}})
        return SaveBookResult(resource_id=str(existing["_id"]), created=False)

    existing = await db.resources.find_one({"user_id": uid, "book_key": book.key})
    if existing:
        return await already_saved(existing)

    if await db.resources.count_documents({"user_id": uid}) >= MAX_RESOURCES_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_RESOURCES_PER_USER} resources")
    subject_oid, _ = await resolve_topic_subject(db, user, data.subject_id, None)
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": uid,
        "title": f"{book.title} ({book.author})"[:200],
        "url": book.url,
        "type": "book",
        "note": book.why[:MAX_NOTE_CHARS],
        "subject_id": subject_oid,
        "topic_id": None,
        "tags": [exam_tag, book.level],
        "book_key": book.key,
        "created_at": now,
        "updated_at": now,
    }
    try:
        result = await db.resources.insert_one(doc)
    except DuplicateKeyError:  # a second click won the race: use the copy it stored
        return await already_saved(await db.resources.find_one({"user_id": uid, "book_key": book.key}))
    return SaveBookResult(resource_id=str(result.inserted_id), created=True)
