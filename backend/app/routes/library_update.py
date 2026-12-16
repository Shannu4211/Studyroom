"""Syllabus updates for exams added from the exam library (update #22).

GET  /api/exams/{id}/library-update  what changed in the official syllabus since you added the exam
POST /api/exams/{id}/library-update  apply the changes you picked (or none = dismiss); either way your
                                     copy is then marked up to date, so the notice goes away.
Nothing is changed without the user asking. Every query filters by user_id.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.catalog import CatalogExam, TopicRef, get_catalog
from app.core.database import get_db
from app.core.library_update import changes_for_user
from app.core.objectid import get_owned
from app.core.security import get_current_user
from app.routes.syllabus import MAX_SUBJECTS_PER_EXAM, MAX_TOPICS_PER_SUBJECT, _unlink_topics
from app.routes.syllabus_tools import _new_topic

router = APIRouter(prefix="/api/exams", tags=["exam library"])

MAX_ITEMS = 1000


class VersionNote(BaseModel):
    version: int
    date: str
    summary: str


class AddedTopic(BaseModel):
    subject: str
    topic: str
    new_subject: bool  # True = the subject isn't in your copy yet; it will be created


class RemovedTopic(BaseModel):
    subject: str
    topic: str
    topic_id: str
    status: str  # so the app can warn before removing a topic you've already studied


class RenamedTopic(BaseModel):
    subject: str
    old: str
    new: str
    topic_id: str


class LibraryUpdateOut(BaseModel):
    your_version: int
    latest_version: int
    update_available: bool
    notes: list[VersionNote]  # what changed in each newer version, oldest first
    added: list[AddedTopic]
    removed: list[RemovedTopic]
    renamed: list[RenamedTopic]


class RenameRef(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    old: str = Field(min_length=1, max_length=200)


class ApplyBody(BaseModel):
    """The changes you picked, named exactly as GET returned them. All empty = just dismiss."""

    add: list[TopicRef] = Field(default_factory=list, max_length=MAX_ITEMS)
    rename: list[RenameRef] = Field(default_factory=list, max_length=MAX_ITEMS)
    remove: list[TopicRef] = Field(default_factory=list, max_length=MAX_ITEMS)


class ApplyResult(BaseModel):
    added: int
    renamed: int
    removed: int


async def _library_exam(exam_id: str, user: dict) -> tuple[dict, CatalogExam]:
    exam = await get_owned(get_db().exams, exam_id, user, "Exam")  # another user's exam -> 404
    source = get_catalog().get(exam.get("catalog_id"))
    if source is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This exam wasn't added from the exam library")
    return exam, source


@router.get("/{exam_id}/library-update", response_model=LibraryUpdateOut)
async def get_library_update(exam_id: str, user: dict = Depends(get_current_user)):
    exam, source = await _library_exam(exam_id, user)
    yours = exam.get("catalog_version") or 1
    if source.version <= yours:
        return LibraryUpdateOut(
            your_version=yours, latest_version=source.version, update_available=False, notes=[], added=[], removed=[], renamed=[]
        )
    found = await changes_for_user(get_db(), user, exam, source)
    return LibraryUpdateOut(
        your_version=yours,
        latest_version=source.version,
        update_available=True,
        notes=[
            VersionNote(version=c.version, date=c.date, summary=c.summary)
            for c in sorted(source.changelog, key=lambda c: c.version)
            if c.version > yours
        ],
        added=[AddedTopic(subject=a["subject"], topic=a["topic"], new_subject=a["new_subject"]) for a in found["added"]],
        removed=[
            RemovedTopic(subject=r["subject"], topic=r["topic"], topic_id=str(r["doc"]["_id"]), status=r["doc"]["status"])
            for r in found["removed"]
        ],
        renamed=[
            RenamedTopic(subject=r["subject"], old=r["old"], new=r["new"], topic_id=str(r["doc"]["_id"]))
            for r in found["renamed"]
        ],
    )


async def _next_order(collection, query: dict) -> int:
    last = await collection.find(query).sort("order", -1).limit(1).to_list(1)
    return last[0].get("order", 0) + 1 if last else 0


@router.post("/{exam_id}/library-update", response_model=ApplyResult)
async def apply_library_update(exam_id: str, data: ApplyBody, user: dict = Depends(get_current_user)):
    db = get_db()
    uid = user["_id"]
    exam, source = await _library_exam(exam_id, user)
    if source.version <= (exam.get("catalog_version") or 1):
        if data.add or data.rename or data.remove:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your syllabus is already up to date. Reload the page.")
        return ApplyResult(added=0, renamed=0, removed=0)

    found = await changes_for_user(db, user, exam, source)
    # Everything picked must be part of this update (as GET showed it); check ALL before changing anything.
    added = {(a["subject"], a["topic"]): a for a in found["added"]}
    renamed = {(r["subject"], r["old"]): r for r in found["renamed"]}
    removed = {(r["subject"], r["topic"]): r for r in found["removed"]}
    picks_add = [added.get((x.subject, x.topic)) for x in data.add]
    picks_rename = [renamed.get((x.subject, x.old)) for x in data.rename]
    picks_remove = [removed.get((x.subject, x.topic)) for x in data.remove]
    if None in picks_add or None in picks_rename or None in picks_remove:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Some of the picked changes aren't part of this update. Reload the page.")
    # The same pick sent twice counts once (each pick is one item from `found`, so we can dedupe by identity).
    picks_add = list({id(a): a for a in picks_add}.values())
    picks_rename = list({id(r): r for r in picks_rename}.values())
    picks_remove = list({id(r): r for r in picks_remove}.values())

    # Limits, checked up front too
    subjects = found["subjects"]  # {folded name: subject document}
    new_subjects = {a["subject"].strip().casefold() for a in picks_add} - set(subjects)
    if len(subjects) + len(new_subjects) > MAX_SUBJECTS_PER_EXAM:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"An exam can have at most {MAX_SUBJECTS_PER_EXAM} subjects")
    per_subject: dict[str, int] = {}  # folded subject name -> topics to add to it
    for a in picks_add:
        key = a["subject"].strip().casefold()
        per_subject[key] = per_subject.get(key, 0) + 1
    for name, extra in per_subject.items():
        existing = subjects.get(name)
        have = await db.topics.count_documents({"user_id": uid, "subject_id": existing["_id"]}) if existing else 0
        if have + extra > MAX_TOPICS_PER_SUBJECT:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"A subject can have at most {MAX_TOPICS_PER_SUBJECT} topics")

    # 1. Renames keep everything (status, revisions, notes); only the name changes.
    for r in picks_rename:
        await db.topics.update_one({"_id": r["doc"]["_id"], "user_id": uid}, {"$set": {"name": r["new"]}})

    # 2. Removals work like deleting the topic by hand: notes, tasks etc. are kept, just unlinked.
    remove_ids = [r["doc"]["_id"] for r in picks_remove]
    if remove_ids:
        await _unlink_topics(db, user, {"_id": {"$in": remove_ids}})
        await db.topics.delete_many({"user_id": uid, "_id": {"$in": remove_ids}})

    # 3. New topics: "not started", at the end of their subject (a new subject goes at the end of the exam).
    added_count = 0
    for a in picks_add:
        key = a["subject"].strip().casefold()
        subject = subjects.get(key)
        if subject is None:
            subject = {
                "user_id": uid,
                "exam_id": exam["_id"],
                "name": a["subject"],
                "order": await _next_order(db.subjects, {"user_id": uid, "exam_id": exam["_id"]}),
            }
            subject["_id"] = (await db.subjects.insert_one(subject)).inserted_id
            subjects[key] = subject
        order = await _next_order(db.topics, {"user_id": uid, "subject_id": subject["_id"]})
        await db.topics.insert_one(_new_topic(uid, exam["_id"], subject["_id"], a["topic"], order))
        added_count += 1

    # Your copy is now up to date with the library (whatever you picked), so the notice goes away.
    await db.exams.update_one(
        {"_id": exam["_id"], "user_id": uid},
        {"$set": {"catalog_version": source.version, "catalog_updated_at": datetime.now(timezone.utc)}},
    )
    return ApplyResult(added=added_count, renamed=len(picks_rename), removed=len(remove_ids))
