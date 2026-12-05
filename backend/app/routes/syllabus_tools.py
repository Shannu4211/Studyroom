"""Syllabus tools: duplicate an exam, import topics from text, and copy a syllabus as text.

Every route needs a logged-in user and every query filters by user_id.
"""
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, StringConstraints

from app.core.database import get_db
from app.core.objectid import get_owned
from app.core.security import get_current_user
from app.core.syllabus_import import OutlineError, build_outline, parse_outline
from app.routes.syllabus import MAX_EXAMS_PER_USER, MAX_SUBJECTS_PER_EXAM, MAX_TOPICS_PER_SUBJECT
from app.schemas.syllabus import ExamOut, exam_to_out, make_progress

router = APIRouter(prefix="/api/exams", tags=["syllabus tools"])

MAX_IMPORT_CHARS = 50_000

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class DuplicateBody(BaseModel):
    name: Name | None = None  # default: "<old name> (copy)"


class ImportBody(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_IMPORT_CHARS)
    preview: bool = False  # true = only count what would happen, change nothing


class ImportResult(BaseModel):
    preview: bool
    subjects_created: int
    subjects_reused: int  # subjects that already existed (topics were added to them)
    topics_created: int
    topics_skipped: int  # topics that already existed in that subject


class Outline(BaseModel):
    text: str


def _new_topic(user_id, exam_id, subject_id, name: str, order: int) -> dict:
    """A fresh topic, exactly like one added by hand: not started, no notes, no revision."""
    return {
        "user_id": user_id,
        "subject_id": subject_id,
        "exam_id": exam_id,
        "name": name,
        "status": "not_started",
        "notes_count": 0,
        "last_studied_at": None,
        "next_revision_at": None,
        "revision_stage": 0,
        "order": order,
    }


@router.post("/{exam_id}/duplicate", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
async def duplicate_exam(exam_id: str, data: DuplicateBody, user: dict = Depends(get_current_user)):
    """Copy an exam with all its subjects and topics. Progress, notes and revisions are NOT copied:
    the copy starts fresh (handy for a new attempt year, or to prepare a syllabus for a friend)."""
    db = get_db()
    uid = user["_id"]
    source = await get_owned(db.exams, exam_id, user, "Exam")
    if await db.exams.count_documents({"user_id": uid}) >= MAX_EXAMS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_EXAMS_PER_USER} exams")

    exam = {
        "user_id": uid,
        "name": data.name or f"{source['name']} (copy)"[:200],
        "exam_date": source.get("exam_date"),
        "created_at": datetime.now(timezone.utc),
    }
    exam["_id"] = (await db.exams.insert_one(exam)).inserted_id

    subjects = await db.subjects.find({"user_id": uid, "exam_id": source["_id"]}).sort("order", 1).to_list()
    total_topics = 0
    for s in subjects:
        new_subject = {"user_id": uid, "exam_id": exam["_id"], "name": s["name"], "order": s.get("order", 0)}
        new_subject["_id"] = (await db.subjects.insert_one(new_subject)).inserted_id
        topics = await db.topics.find({"user_id": uid, "subject_id": s["_id"]}).sort("order", 1).to_list()
        if topics:
            await db.topics.insert_many(
                [_new_topic(uid, exam["_id"], new_subject["_id"], t["name"], t.get("order", 0)) for t in topics]
            )
            total_topics += len(topics)
    return exam_to_out(exam, make_progress(total_topics, 0))


@router.get("/{exam_id}/outline", response_model=Outline)
async def exam_outline(exam_id: str, user: dict = Depends(get_current_user)):
    """The exam's subjects and topics as text (the same format Import reads)."""
    db = get_db()
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    subjects = await db.subjects.find({"user_id": user["_id"], "exam_id": exam["_id"]}).sort("order", 1).to_list()
    parts = []
    for s in subjects:
        topics = await db.topics.find({"user_id": user["_id"], "subject_id": s["_id"]}, {"name": 1}).sort("order", 1).to_list()
        parts.append((s["name"], [t["name"] for t in topics]))
    return Outline(text=build_outline(parts))


@router.post("/{exam_id}/import", response_model=ImportResult)
async def import_outline(exam_id: str, data: ImportBody, user: dict = Depends(get_current_user)):
    """Add subjects and topics from text. Subjects with the same name are reused, topics that
    already exist are skipped, so importing the same text twice adds nothing."""
    db = get_db()
    uid = user["_id"]
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    try:
        parsed = parse_outline(data.text)
    except OutlineError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))

    existing = await db.subjects.find({"user_id": uid, "exam_id": exam["_id"]}).to_list()
    by_name = {s["name"].casefold(): s for s in existing}
    new_subjects = [p for p in parsed if p.name.casefold() not in by_name]
    if len(existing) + len(new_subjects) > MAX_SUBJECTS_PER_EXAM:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"An exam can have at most {MAX_SUBJECTS_PER_EXAM} subjects")

    # Work out every change first, so nothing is written if any limit would be broken.
    plan = []  # (parsed subject, existing subject doc or None, new topic names, next order)
    skipped = 0
    for p in parsed:
        subject = by_name.get(p.name.casefold())
        have: list = []
        if subject:
            have = await db.topics.find({"user_id": uid, "subject_id": subject["_id"]}, {"name": 1, "order": 1}).to_list()
        have_names = {t["name"].casefold() for t in have}
        fresh = [name for name in p.topics if name.casefold() not in have_names]
        skipped += len(p.topics) - len(fresh)
        if len(have) + len(fresh) > MAX_TOPICS_PER_SUBJECT:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, f'"{p.name}" would have more than {MAX_TOPICS_PER_SUBJECT} topics'
            )
        next_order = max((t.get("order", 0) for t in have), default=-1) + 1
        plan.append((p, subject, fresh, next_order))

    result = ImportResult(
        preview=data.preview,
        subjects_created=len(new_subjects),
        subjects_reused=len(parsed) - len(new_subjects),
        topics_created=sum(len(fresh) for _, _, fresh, _ in plan),
        topics_skipped=skipped,
    )
    if data.preview:
        return result

    subject_order = max((s.get("order", 0) for s in existing), default=-1) + 1
    for p, subject, fresh, next_order in plan:
        if subject is None:
            subject = {"user_id": uid, "exam_id": exam["_id"], "name": p.name, "order": subject_order}
            subject["_id"] = (await db.subjects.insert_one(subject)).inserted_id
            subject_order += 1
        if fresh:
            await db.topics.insert_many(
                [_new_topic(uid, exam["_id"], subject["_id"], name, next_order + i) for i, name in enumerate(fresh)]
            )
    return result
