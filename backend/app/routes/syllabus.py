"""Syllabus tracker: exams -> subjects -> topics.

Every route needs a logged-in user, and every query filters by user_id,
so one user can never read or change another user's data.
"""
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.core.objectid import get_owned
from app.core.priority import topics_out
from app.core.progress import progress_by
from app.core.revision import clear_schedule, schedule_when_done, utc_today
from app.core.security import get_current_user
from app.schemas.syllabus import (
    ExamCreate,
    ExamOut,
    ExamUpdate,
    SubjectCreate,
    SubjectBrief,
    SubjectOut,
    SubjectUpdate,
    TopicCreate,
    TopicOut,
    TopicUpdate,
    exam_to_out,
    make_progress,
    subject_to_out,
    topic_to_out,
)

router = APIRouter(prefix="/api", tags=["syllabus"])

# Limits keep us far below the free 512 MB Atlas storage.
MAX_EXAMS_PER_USER = 20
MAX_SUBJECTS_PER_EXAM = 50
MAX_TOPICS_PER_SUBJECT = 500


# ---------- small helpers ----------
async def _next_order(collection, query: dict) -> int:
    """Order for a new item = highest existing order + 1."""
    last = await collection.find(query).sort("order", -1).limit(1).to_list(1)
    return last[0].get("order", 0) + 1 if last else 0


async def _unlink_subjects(db, user: dict, subject_match: dict) -> None:
    """Notes, study sessions and resources are never deleted with the syllabus: they just lose
    their subject and topic. (Study time stays in the stats, under "No subject".)

    `subject_match` picks the subjects that are about to be deleted,
    e.g. {"subject_id": id} or {"subject_id": {"$in": ids}}.
    """
    for collection in (db.notes, db.study_sessions, db.resources, db.pyqs):
        await collection.update_many(
            {"user_id": user["_id"], **subject_match},
            {"$set": {"subject_id": None, "topic_id": None}},
        )
    # Mock tests keep their list of weak subjects, minus the deleted ones.
    target = subject_match["subject_id"]  # one id, or {"$in": [ids]}
    await db.mock_tests.update_many(
        {"user_id": user["_id"], "weak_subject_ids": target}, {"$pull": {"weak_subject_ids": target}}
    )


async def _unlink_topics(db, user: dict, topic_match: dict) -> None:
    """Notes, planner tasks, study sessions, resources and current-affairs entries lose their
    topic link when the topic goes.

    `topic_match` picks the topics that are about to be deleted, e.g. {"exam_id": id}.
    Notes, sessions and resources keep their subject, because a topic delete does not delete the subject.
    """
    topics = await db.topics.find({"user_id": user["_id"], **topic_match}, {"_id": 1}).to_list()
    if not topics:
        return
    topic_ids = {"$in": [t["_id"] for t in topics]}
    for collection, field in (
        (db.notes, "topic_id"),
        (db.tasks, "topic_id"),
        (db.study_sessions, "topic_id"),
        (db.resources, "topic_id"),
        (db.pyqs, "topic_id"),
        (db.current_affairs, "linked_topic_id"),
    ):
        await collection.update_many({"user_id": user["_id"], field: topic_ids}, {"$set": {field: None}})


# ---------- Exams ----------
@router.get("/exams", response_model=list[ExamOut])
async def list_exams(user: dict = Depends(get_current_user)):
    db = get_db()
    exams = await db.exams.find({"user_id": user["_id"]}).sort("created_at", 1).to_list(MAX_EXAMS_PER_USER)
    progress = await progress_by(db.topics, user["_id"], "exam_id")
    return [exam_to_out(e, progress.get(e["_id"], make_progress())) for e in exams]


@router.post("/exams", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
async def create_exam(data: ExamCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.exams.count_documents({"user_id": user["_id"]}) >= MAX_EXAMS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_EXAMS_PER_USER} exams")
    doc = {
        "user_id": user["_id"],
        "name": data.name,
        "exam_date": data.exam_date,
        "created_at": datetime.now(timezone.utc),
    }
    result = await db.exams.insert_one(doc)
    doc["_id"] = result.inserted_id
    return exam_to_out(doc, make_progress())


@router.patch("/exams/{exam_id}", response_model=ExamOut)
async def update_exam(exam_id: str, data: ExamUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name") is None:
        changes.pop("name", None)  # a name can't be cleared
    if changes:
        await db.exams.update_one({"_id": exam["_id"], "user_id": user["_id"]}, {"$set": changes})
        exam.update(changes)
    progress = await progress_by(db.topics, user["_id"], "exam_id", {"exam_id": exam["_id"]})
    return exam_to_out(exam, progress.get(exam["_id"], make_progress()))


@router.delete("/exams/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(exam_id: str, user: dict = Depends(get_current_user)):
    """Deletes the exam and everything inside it."""
    db = get_db()
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    owner = {"user_id": user["_id"], "exam_id": exam["_id"]}
    # Notes, tasks and study sessions are never deleted with the syllabus: they are just unlinked.
    subject_ids = [s["_id"] for s in await db.subjects.find(owner).to_list()]
    await _unlink_subjects(db, user, {"subject_id": {"$in": subject_ids}})
    await _unlink_topics(db, user, {"exam_id": exam["_id"]})
    await db.mock_tests.update_many(owner, {"$set": {"exam_id": None}})  # mock tests are kept, just unlinked
    await db.topics.delete_many(owner)
    await db.subjects.delete_many(owner)
    await db.exams.delete_one({"_id": exam["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Subjects ----------
@router.get("/subjects", response_model=list[SubjectBrief])
async def list_all_subjects(user: dict = Depends(get_current_user)):
    """Every subject of the user across all exams (used by the Notes "link to subject" dropdown)."""
    db = get_db()
    exams = await db.exams.find({"user_id": user["_id"]}).sort("created_at", 1).to_list(MAX_EXAMS_PER_USER)
    position = {e["_id"]: i for i, e in enumerate(exams)}
    subjects = await db.subjects.find({"user_id": user["_id"]}).to_list(MAX_EXAMS_PER_USER * MAX_SUBJECTS_PER_EXAM)
    subjects = [s for s in subjects if s["exam_id"] in position]
    subjects.sort(key=lambda s: (position[s["exam_id"]], s.get("order", 0)))
    return [
        SubjectBrief(id=str(s["_id"]), exam_id=str(s["exam_id"]), exam_name=exams[position[s["exam_id"]]]["name"], name=s["name"])
        for s in subjects
    ]


@router.get("/exams/{exam_id}/subjects", response_model=list[SubjectOut])
async def list_subjects(exam_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    query = {"user_id": user["_id"], "exam_id": exam["_id"]}
    subjects = await db.subjects.find(query).sort("order", 1).to_list(MAX_SUBJECTS_PER_EXAM)
    progress = await progress_by(db.topics, user["_id"], "subject_id", {"exam_id": exam["_id"]})
    return [subject_to_out(s, progress.get(s["_id"], make_progress())) for s in subjects]


@router.post("/exams/{exam_id}/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
async def create_subject(exam_id: str, data: SubjectCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    query = {"user_id": user["_id"], "exam_id": exam["_id"]}
    if await db.subjects.count_documents(query) >= MAX_SUBJECTS_PER_EXAM:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"An exam can have at most {MAX_SUBJECTS_PER_EXAM} subjects")
    doc = {**query, "name": data.name, "order": await _next_order(db.subjects, query)}
    result = await db.subjects.insert_one(doc)
    doc["_id"] = result.inserted_id
    return subject_to_out(doc, make_progress())


@router.patch("/subjects/{subject_id}", response_model=SubjectOut)
async def update_subject(subject_id: str, data: SubjectUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    subject = await get_owned(db.subjects, subject_id, user, "Subject")
    await db.subjects.update_one({"_id": subject["_id"], "user_id": user["_id"]}, {"$set": {"name": data.name}})
    subject["name"] = data.name
    progress = await progress_by(db.topics, user["_id"], "subject_id", {"subject_id": subject["_id"]})
    return subject_to_out(subject, progress.get(subject["_id"], make_progress()))


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(subject_id: str, user: dict = Depends(get_current_user)):
    """Deletes the subject and all its topics."""
    db = get_db()
    subject = await get_owned(db.subjects, subject_id, user, "Subject")
    await _unlink_subjects(db, user, {"subject_id": subject["_id"]})
    await _unlink_topics(db, user, {"subject_id": subject["_id"]})
    await db.topics.delete_many({"user_id": user["_id"], "subject_id": subject["_id"]})
    await db.subjects.delete_one({"_id": subject["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Topics ----------
@router.get("/subjects/{subject_id}/topics", response_model=list[TopicOut])
async def list_topics(subject_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    subject = await get_owned(db.subjects, subject_id, user, "Subject")
    query = {"user_id": user["_id"], "subject_id": subject["_id"]}
    topics = await db.topics.find(query).sort("order", 1).to_list(MAX_TOPICS_PER_SUBJECT)
    return await topics_out(db, user, subject, topics)


@router.post("/subjects/{subject_id}/topics", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
async def create_topic(subject_id: str, data: TopicCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    subject = await get_owned(db.subjects, subject_id, user, "Subject")
    query = {"user_id": user["_id"], "subject_id": subject["_id"]}
    if await db.topics.count_documents(query) >= MAX_TOPICS_PER_SUBJECT:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"A subject can have at most {MAX_TOPICS_PER_SUBJECT} topics")
    doc = {
        **query,
        "exam_id": subject["exam_id"],  # kept on the topic so exam progress is one query
        "name": data.name,
        "status": "not_started",
        "notes_count": 0,  # used in Phase 3 (Notes)
        "last_studied_at": None,
        "next_revision_at": None,  # set when the topic is marked done (revision planner)
        "revision_stage": 0,
        "order": await _next_order(db.topics, query),
    }
    result = await db.topics.insert_one(doc)
    doc["_id"] = result.inserted_id
    return (await topics_out(db, user, subject, [doc]))[0]


@router.patch("/topics/{topic_id}", response_model=TopicOut)
async def update_topic(topic_id: str, data: TopicUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    topic = await get_owned(db.topics, topic_id, user, "Topic")
    changes = {}
    if data.name is not None:
        changes["name"] = data.name
    if data.status is not None and data.status != topic["status"]:
        changes["status"] = data.status
        if data.status in ("in_progress", "done"):
            changes["last_studied_at"] = datetime.now(timezone.utc)
        if data.status == "done":
            # Spaced repetition: the first revision is due tomorrow (in the user's own time zone).
            changes.update(schedule_when_done(data.today or utc_today()))
        elif topic["status"] == "done":
            changes.update(clear_schedule())  # no longer done: no revisions until it is done again
    if data.priority is not None:
        changes["priority"] = data.priority  # from now on your choice wins over the suggestion
    if changes:
        await db.topics.update_one({"_id": topic["_id"], "user_id": user["_id"]}, {"$set": changes})
        topic.update(changes)
    subject = await db.subjects.find_one({"_id": topic["subject_id"], "user_id": user["_id"]})
    if subject is None:  # shouldn't happen; just return the topic without a suggestion
        return topic_to_out(topic)
    return (await topics_out(db, user, subject, [topic]))[0]


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(topic_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    topic = await get_owned(db.topics, topic_id, user, "Topic")
    await _unlink_topics(db, user, {"_id": topic["_id"]})
    await db.topics.delete_one({"_id": topic["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Reordering (update #8) ----------
class OrderBody(BaseModel):
    ids: list[str] = Field(max_length=MAX_TOPICS_PER_SUBJECT)  # every item, in the new order


async def _apply_order(collection, user: dict, parent_query: dict, ids: list[str], label: str) -> None:
    """Save a new order. `ids` must be exactly the items that exist (no missing, extra or repeated ids),
    so a stale screen can never scramble or lose anything."""
    existing = await collection.find({"user_id": user["_id"], **parent_query}, {"_id": 1}).to_list()
    existing_ids = {str(d["_id"]) for d in existing}
    if len(ids) != len(set(ids)) or set(ids) != existing_ids:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"The list of {label} has changed. Reload the page and try again."
        )
    for position, item_id in enumerate(ids):
        await collection.update_one({"_id": ObjectId(item_id), "user_id": user["_id"]}, {"$set": {"order": position}})


@router.post("/exams/{exam_id}/subjects/reorder", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_subjects(exam_id: str, data: OrderBody, user: dict = Depends(get_current_user)):
    db = get_db()
    exam = await get_owned(db.exams, exam_id, user, "Exam")
    await _apply_order(db.subjects, user, {"exam_id": exam["_id"]}, data.ids, "subjects")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/subjects/{subject_id}/topics/reorder", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_topics(subject_id: str, data: OrderBody, user: dict = Depends(get_current_user)):
    db = get_db()
    subject = await get_owned(db.subjects, subject_id, user, "Subject")
    await _apply_order(db.topics, user, {"subject_id": subject["_id"]}, data.ids, "topics")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
