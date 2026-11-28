"""Mock test tracker: scores, accuracy, a trend over time and weak subjects.

Percentages are calculated when you ask, never stored.
Every route needs a logged-in user and every query filters by user_id.
"""
from collections import Counter
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.database import get_db
from app.core.objectid import get_owned, parse_object_id
from app.core.security import get_current_user
from app.schemas.mock_tests import (
    MAX_MOCK_TESTS_PER_USER,
    TREND_POINTS,
    MockTestCreate,
    MockTestList,
    MockTestOut,
    MockTestSummary,
    MockTestUpdate,
    WeakSubjectCount,
    accuracy_percent,
    check_numbers,
    mock_test_to_out,
    score_percent,
    trend_point,
)

router = APIRouter(prefix="/api/mock-tests", tags=["mock tests"])

NUMBER_FIELDS = ("total_marks", "scored_marks", "total_questions", "attempted", "correct", "wrong")


async def _exam_oid(db, user: dict, exam_id: str | None):
    if not exam_id:
        return None
    return (await get_owned(db.exams, exam_id, user, "Exam"))["_id"]  # another user's exam -> 404


async def _subject_oids(db, user: dict, subject_ids: list[str]) -> list[ObjectId]:
    """Check every weak subject belongs to this user. Any unknown id -> 404."""
    oids = [parse_object_id(s, "Subject") for s in subject_ids]
    if oids:
        found = await db.subjects.count_documents({"user_id": user["_id"], "_id": {"$in": oids}})
        if found != len(oids):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Subject not found")
    return oids


async def _to_out(db, user_id, docs: list[dict]) -> list[MockTestOut]:
    """Add exam and subject names (one query each, not one per test)."""
    exam_ids = list({d["exam_id"] for d in docs if d.get("exam_id")})
    subject_ids = list({s for d in docs for s in d.get("weak_subject_ids", [])})
    exams: dict = {}
    subjects: dict = {}
    if exam_ids:
        rows = await db.exams.find({"user_id": user_id, "_id": {"$in": exam_ids}}, {"name": 1}).to_list()
        exams = {r["_id"]: r["name"] for r in rows}
    if subject_ids:
        rows = await db.subjects.find({"user_id": user_id, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()
        subjects = {r["_id"]: r["name"] for r in rows}
    return [mock_test_to_out(d, exams.get(d.get("exam_id")), subjects) for d in docs]


async def _filter(db, user: dict, exam_id: str | None) -> dict:
    query: dict = {"user_id": user["_id"]}
    if exam_id:
        query["exam_id"] = await _exam_oid(db, user, exam_id)
    return query


@router.get("", response_model=MockTestList)
async def list_mock_tests(
    exam_id: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    db = get_db()
    query = await _filter(db, user, exam_id)
    total = await db.mock_tests.count_documents(query)
    cursor = db.mock_tests.find(query).sort([("date", -1), ("created_at", -1), ("_id", -1)]).skip(skip).limit(limit)
    docs = await cursor.to_list(limit)
    return MockTestList(items=await _to_out(db, user["_id"], docs), total=total)


@router.get("/summary", response_model=MockTestSummary)
async def summary(exam_id: str | None = None, user: dict = Depends(get_current_user)):
    db = get_db()
    query = await _filter(db, user, exam_id)
    fields = {"name": 1, "date": 1, "created_at": 1, "weak_subject_ids": 1, **{f: 1 for f in NUMBER_FIELDS}}
    # Oldest first. At most 2,000 small documents per user, so this is quick.
    docs = await db.mock_tests.find(query, fields).sort([("date", 1), ("created_at", 1), ("_id", 1)]).to_list(MAX_MOCK_TESTS_PER_USER)
    if not docs:
        return MockTestSummary(count=0, trend=[], weak_subjects=[])

    scores = [score_percent(d) for d in docs]
    accuracies = [a for a in (accuracy_percent(d) for d in docs) if a is not None]
    best = max(docs, key=score_percent)  # the first one wins a tie

    counts = Counter(s for d in docs for s in d.get("weak_subject_ids", []))
    names: dict = {}
    if counts:
        rows = await db.subjects.find({"user_id": user["_id"], "_id": {"$in": list(counts)}}, {"name": 1}).to_list()
        names = {r["_id"]: r["name"] for r in rows}
    weak = [WeakSubjectCount(id=str(s), name=names[s], count=n) for s, n in counts.items() if s in names]
    weak.sort(key=lambda w: (-w.count, w.name))

    return MockTestSummary(
        count=len(docs),
        average_score_percent=round(sum(scores) / len(scores), 1),
        best=trend_point(best),
        latest=trend_point(docs[-1]),
        average_accuracy_percent=round(sum(accuracies) / len(accuracies), 1) if accuracies else None,
        trend=[trend_point(d) for d in docs[-TREND_POINTS:]],
        weak_subjects=weak[:10],
    )


@router.post("", response_model=MockTestOut, status_code=status.HTTP_201_CREATED)
async def create_mock_test(data: MockTestCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.mock_tests.count_documents({"user_id": user["_id"]}) >= MAX_MOCK_TESTS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_MOCK_TESTS_PER_USER} mock tests")
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user["_id"],
        **data.model_dump(exclude={"exam_id", "weak_subject_ids"}),
        "exam_id": await _exam_oid(db, user, data.exam_id),
        "weak_subject_ids": await _subject_oids(db, user, data.weak_subject_ids),
        "created_at": now,
        "updated_at": now,
    }
    result = await db.mock_tests.insert_one(doc)
    doc["_id"] = result.inserted_id
    return (await _to_out(db, user["_id"], [doc]))[0]


@router.patch("/{test_id}", response_model=MockTestOut)
async def update_mock_test(test_id: str, data: MockTestUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    test = await get_owned(db.mock_tests, test_id, user, "Mock test")
    sent = data.model_dump(exclude_unset=True)

    clearable = ("exam_id", "total_questions", "time_taken_min")
    changes = {k: v for k, v in sent.items() if k not in clearable and k != "weak_subject_ids" and v is not None}
    for field in ("total_questions", "time_taken_min"):
        if field in sent:
            changes[field] = sent[field]
    if "exam_id" in sent:
        changes["exam_id"] = await _exam_oid(db, user, sent["exam_id"])
    if sent.get("weak_subject_ids") is not None:
        changes["weak_subject_ids"] = await _subject_oids(db, user, sent["weak_subject_ids"])

    # The numbers must still fit together after this change.
    merged = {f: changes[f] if f in changes else test.get(f) for f in NUMBER_FIELDS}
    try:
        check_numbers(**merged)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))

    if changes:
        changes["updated_at"] = datetime.now(timezone.utc)
        await db.mock_tests.update_one({"_id": test["_id"], "user_id": user["_id"]}, {"$set": changes})
        test.update(changes)
    return (await _to_out(db, user["_id"], [test]))[0]


@router.delete("/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mock_test(test_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    test = await get_owned(db.mock_tests, test_id, user, "Mock test")
    await db.mock_tests.delete_one({"_id": test["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
