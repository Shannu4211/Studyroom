"""Previous-year question (PYQ) tracker (update #10).

Log questions from past papers, linked to a subject / topic, with how you did and whether to redo them.
Every route needs a logged-in user and every query filters by user_id.
"""
import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.core.database import get_db
from app.core.links import link_changes, resolve_topic_subject
from app.core.names import topic_and_subject_names
from app.core.objectid import get_owned, parse_object_id
from app.core.papers import check_paper_url, paper_title
from app.core.security import get_current_user
from app.core.timeutil import as_utc

router = APIRouter(prefix="/api/pyqs", tags=["pyqs"])

MAX_PYQS_PER_USER = 5000
PyqStatus = Literal["unattempted", "correct", "wrong"]
# The question text is optional (update #24): typing a whole question is a lot of work, so a question
# NUMBER in the paper is enough ("57"), together with the paper link. One of the two is required.
Question = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
QuestionNo = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)]
NEEDS_QUESTION = "Write the question, or its number in the paper"
Paper = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Year = Annotated[int, Field(ge=1950, le=2100)]


class PyqCreate(BaseModel):
    year: Year
    paper: Paper = ""  # e.g. "GS Paper 1", "Prelims"
    question: Question = ""
    question_no: QuestionNo = ""  # e.g. "57"
    paper_url: str | None = Field(default=None, max_length=500)  # an official past paper from the exam library
    status: PyqStatus = "unattempted"
    redo: bool = False
    notes: Notes = ""
    subject_id: str | None = None
    topic_id: str | None = None  # if set, the subject is filled in automatically

    @model_validator(mode="after")
    def _has_a_question(self):
        if not self.question and not self.question_no:
            raise ValueError(NEEDS_QUESTION)
        return self


class PyqUpdate(BaseModel):
    year: Year | None = None
    paper: Paper | None = None
    question: Question | None = None
    question_no: QuestionNo | None = None
    paper_url: str | None = Field(default=None, max_length=500)  # null removes the link
    status: PyqStatus | None = None
    redo: bool | None = None
    notes: Notes | None = None
    subject_id: str | None = None  # null = unlink
    topic_id: str | None = None


class PyqOut(BaseModel):
    id: str
    year: int
    paper: str
    question: str
    question_no: str = ""
    paper_url: str | None = None  # the official paper this question is from
    paper_title: str | None = None
    status: PyqStatus
    redo: bool
    notes: str
    subject_id: str | None = None
    subject_name: str | None = None
    topic_id: str | None = None
    topic_name: str | None = None
    created_at: datetime
    updated_at: datetime


class PyqCounts(BaseModel):
    total: int
    correct: int
    wrong: int
    unattempted: int
    redo: int


class PyqList(BaseModel):
    items: list[PyqOut]
    total: int  # matching the filters
    counts: PyqCounts  # all your PYQs


def _out(doc: dict, topics: dict, subjects: dict) -> PyqOut:
    return PyqOut(
        id=str(doc["_id"]),
        year=doc["year"],
        paper=doc.get("paper", ""),
        question=doc.get("question", ""),
        question_no=doc.get("question_no", ""),
        paper_url=doc.get("paper_url"),
        paper_title=paper_title(doc.get("paper_url")),
        status=doc.get("status", "unattempted"),
        redo=doc.get("redo", False),
        notes=doc.get("notes", ""),
        subject_id=str(doc["subject_id"]) if doc.get("subject_id") else None,
        subject_name=subjects.get(doc.get("subject_id")),
        topic_id=str(doc["topic_id"]) if doc.get("topic_id") else None,
        topic_name=topics.get(doc.get("topic_id")),
        created_at=as_utc(doc["created_at"]),
        updated_at=as_utc(doc["updated_at"]),
    )


async def _to_out(db, user_id, docs):
    topics, subjects = await topic_and_subject_names(db, user_id, docs)
    return [_out(d, topics, subjects) for d in docs]


@router.get("", response_model=PyqList)
async def list_pyqs(
    q: str | None = Query(default=None, max_length=100),
    year: int | None = Query(default=None, ge=1950, le=2100),
    status_filter: PyqStatus | None = Query(default=None, alias="status"),
    redo: bool | None = None,
    subject_id: str | None = None,
    topic_id: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    user: dict = Depends(get_current_user),
):
    db = get_db()
    uid = user["_id"]
    query: dict = {"user_id": uid}
    if year is not None:
        query["year"] = year
    if status_filter:
        query["status"] = status_filter
    if redo is not None:
        query["redo"] = redo
    if subject_id:
        query["subject_id"] = parse_object_id(subject_id, "Subject")
    if topic_id:
        query["topic_id"] = parse_object_id(topic_id, "Topic")
    if q and q.strip():
        pattern = {"$regex": re.escape(q.strip()), "$options": "i"}
        query["$or"] = [{"question": pattern}, {"notes": pattern}, {"paper": pattern}, {"question_no": pattern}]

    total = await db.pyqs.count_documents(query)
    docs = await db.pyqs.find(query).sort([("year", -1), ("created_at", -1), ("_id", -1)]).skip(skip).limit(limit).to_list(limit)
    counts = PyqCounts(
        total=await db.pyqs.count_documents({"user_id": uid}),
        correct=await db.pyqs.count_documents({"user_id": uid, "status": "correct"}),
        wrong=await db.pyqs.count_documents({"user_id": uid, "status": "wrong"}),
        unattempted=await db.pyqs.count_documents({"user_id": uid, "status": "unattempted"}),
        redo=await db.pyqs.count_documents({"user_id": uid, "redo": True}),
    )
    return PyqList(items=await _to_out(db, uid, docs), total=total, counts=counts)


@router.post("", response_model=PyqOut, status_code=status.HTTP_201_CREATED)
async def create_pyq(data: PyqCreate, user: dict = Depends(get_current_user)):
    db = get_db()
    if await db.pyqs.count_documents({"user_id": user["_id"]}) >= MAX_PYQS_PER_USER:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You can have at most {MAX_PYQS_PER_USER} PYQs")
    if data.paper_url:
        check_paper_url(data.paper_url)
    subject_oid, topic_oid = await resolve_topic_subject(db, user, data.subject_id, data.topic_id)
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user["_id"],
        **data.model_dump(exclude={"subject_id", "topic_id"}),
        "subject_id": subject_oid,
        "topic_id": topic_oid,
        "created_at": now,
        "updated_at": now,
    }
    doc["_id"] = (await db.pyqs.insert_one(doc)).inserted_id
    return (await _to_out(db, user["_id"], [doc]))[0]


@router.patch("/{pyq_id}", response_model=PyqOut)
async def update_pyq(pyq_id: str, data: PyqUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await get_owned(db.pyqs, pyq_id, user, "PYQ")
    sent = data.model_dump(exclude_unset=True)
    changes = {k: v for k, v in sent.items() if k not in ("subject_id", "topic_id", "paper_url") and v is not None}
    if "paper_url" in sent:  # null removes the link
        if sent["paper_url"]:
            check_paper_url(sent["paper_url"])
        changes["paper_url"] = sent["paper_url"]
    # A question still needs its text or its number after this change.
    if not changes.get("question", doc.get("question", "")) and not changes.get("question_no", doc.get("question_no", "")):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, NEEDS_QUESTION)
    links = await link_changes(db, user, doc, sent)
    if links is not None:
        changes.update(links)
    if changes:
        changes["updated_at"] = datetime.now(timezone.utc)
        await db.pyqs.update_one({"_id": doc["_id"], "user_id": user["_id"]}, {"$set": changes})
        doc.update(changes)
    return (await _to_out(db, user["_id"], [doc]))[0]


@router.delete("/{pyq_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pyq(pyq_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    doc = await get_owned(db.pyqs, pyq_id, user, "PYQ")
    await db.pyqs.delete_one({"_id": doc["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
