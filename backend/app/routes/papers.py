"""Past papers of YOUR exams (update #24): what the Mock Tests and PYQ pages show.

GET /api/mock-tests/exams        your exams as cards: how many official papers, how many tests you logged
GET /api/exams/{id}/papers       one of your exams: its official past papers, each with your attempts and
                                 how many PYQs you noted from it

The papers themselves come from the exam library (official links only, see core/catalog.py). Exams you made
by hand have none. Every query filters by user_id.
"""
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.catalog import get_catalog
from app.core.database import get_db
from app.core.objectid import get_owned
from app.core.security import get_current_user
from app.routes.catalog import PastPaperOut, _past_papers_out
from app.routes.syllabus import MAX_EXAMS_PER_USER
from app.schemas.mock_tests import MAX_MOCK_TESTS_PER_USER

router = APIRouter(prefix="/api", tags=["past papers"])


class MockExamCard(BaseModel):
    exam_id: str
    name: str
    exam_date: str | None = None
    catalog_id: str | None = None
    paper_count: int  # official past papers available for it
    tests: int  # mock tests you logged for it
    last_score_percent: float | None = None
    last_test_date: str | None = None


class MockExamsOut(BaseModel):
    exams: list[MockExamCard]
    other_tests: int  # tests not linked to any exam


class PaperAttempt(BaseModel):
    test_id: str
    date: str
    scored_marks: float
    total_marks: float
    score_percent: float


class PaperWithYou(PastPaperOut):
    attempts: int = 0  # how many times you logged a score for it in this exam
    latest: PaperAttempt | None = None  # your latest attempt
    pyq_count: int = 0  # PYQs you noted from this paper


class ExamPapersOut(BaseModel):
    exam_id: str
    exam_name: str
    catalog_id: str | None = None
    conducting_body: str | None = None  # of the library exam
    official_url: str | None = None  # the exam body's own website
    papers: list[PaperWithYou]


def _percent(doc: dict) -> float:
    return round(doc["scored_marks"] * 100 / doc["total_marks"], 1)


@router.get("/mock-tests/exams", response_model=MockExamsOut)
async def mock_test_exams(user: dict = Depends(get_current_user)):
    db = get_db()
    uid = user["_id"]
    exams = await db.exams.find({"user_id": uid}).sort("created_at", 1).to_list(MAX_EXAMS_PER_USER)
    fields = {"exam_id": 1, "date": 1, "scored_marks": 1, "total_marks": 1}
    tests = (
        await db.mock_tests.find({"user_id": uid}, fields)
        .sort([("date", -1), ("created_at", -1), ("_id", -1)])
        .to_list(MAX_MOCK_TESTS_PER_USER)
    )
    count: dict = {}
    latest: dict = {}  # exam _id -> its newest test (the list is newest first)
    other = 0
    for t in tests:
        if t.get("exam_id") is None:
            other += 1
            continue
        count[t["exam_id"]] = count.get(t["exam_id"], 0) + 1
        latest.setdefault(t["exam_id"], t)

    catalog = get_catalog()
    today = date.today().isoformat()
    cards = []
    for e in exams:
        source = catalog.get(e.get("catalog_id"))
        last = latest.get(e["_id"])
        cards.append(
            MockExamCard(
                exam_id=str(e["_id"]),
                name=e["name"],
                exam_date=e.get("exam_date"),
                catalog_id=e.get("catalog_id"),
                paper_count=len(source.past_papers) if source else 0,
                tests=count.get(e["_id"], 0),
                last_score_percent=_percent(last) if last else None,
                last_test_date=last["date"] if last else None,
            )
        )
    # Nearest upcoming exam first, then the others in the order you added them.
    # (The server's today is only used to tell "upcoming" from "past"; a day's difference doesn't matter here.)
    cards.sort(key=lambda c: (0, c.exam_date) if c.exam_date and c.exam_date >= today else (1, ""))
    return MockExamsOut(exams=cards, other_tests=other)


@router.get("/exams/{exam_id}/papers", response_model=ExamPapersOut)
async def exam_papers(exam_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    uid = user["_id"]
    exam = await get_owned(db.exams, exam_id, user, "Exam")  # someone else's exam -> 404
    source = get_catalog().get(exam.get("catalog_id"))
    out = ExamPapersOut(exam_id=str(exam["_id"]), exam_name=exam["name"], catalog_id=exam.get("catalog_id"), papers=[])
    if source is None:
        return out
    out.conducting_body, out.official_url = source.conducting_body, source.official_url

    papers = _past_papers_out(source)
    urls = [p["url"] for p in papers]
    attempts: dict = {}  # paper url -> [count, newest test]
    if urls:
        tests = (
            await db.mock_tests.find(
                {"user_id": uid, "exam_id": exam["_id"], "paper_url": {"$in": urls}},
                {"paper_url": 1, "date": 1, "scored_marks": 1, "total_marks": 1},
            )
            .sort([("date", -1), ("created_at", -1), ("_id", -1)])
            .to_list(MAX_MOCK_TESTS_PER_USER)
        )
        for t in tests:
            row = attempts.setdefault(t["paper_url"], [0, t])  # the first one seen is the newest
            row[0] += 1
        noted = await db.pyqs.find({"user_id": uid, "paper_url": {"$in": urls}}, {"paper_url": 1}).to_list(5000)
    else:
        noted = []
    pyq_count: dict = {}
    for q in noted:
        pyq_count[q["paper_url"]] = pyq_count.get(q["paper_url"], 0) + 1

    out.papers = [
        PaperWithYou(
            **p,
            attempts=attempts[p["url"]][0] if p["url"] in attempts else 0,
            latest=(
                PaperAttempt(
                    test_id=str(attempts[p["url"]][1]["_id"]),
                    date=attempts[p["url"]][1]["date"],
                    scored_marks=attempts[p["url"]][1]["scored_marks"],
                    total_marks=attempts[p["url"]][1]["total_marks"],
                    score_percent=_percent(attempts[p["url"]][1]),
                )
                if p["url"] in attempts
                else None
            ),
            pyq_count=pyq_count.get(p["url"], 0),
        )
        for p in papers
    ]
    return out
