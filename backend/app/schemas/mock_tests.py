from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.core.timeutil import as_utc, check_date_str

# Limits keep us far below the free 512 MB Atlas storage (~1 KB per test).
MAX_MOCK_TESTS_PER_USER = 2000
MAX_NOTES_CHARS = 2000
MAX_WEAK_SUBJECTS = 10
TREND_POINTS = 20

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_NOTES_CHARS)]
# Marks can have decimals (e.g. 2 marks per question, -0.66 for a wrong answer).
Marks = Annotated[float, Field(ge=-10_000, le=10_000)]
Count = Annotated[int, Field(ge=0, le=1000)]


def check_numbers(total_marks, scored_marks, total_questions, attempted, correct, wrong) -> None:
    """The rules that link the numbers together. Raises ValueError with a clear message."""
    if total_marks is not None and total_marks <= 0:
        raise ValueError("Total marks must be more than 0")
    if scored_marks > total_marks:
        raise ValueError("Scored marks can't be more than total marks")
    if scored_marks < -total_marks:
        raise ValueError("Scored marks can't be below minus the total marks")
    if correct + wrong > attempted:
        raise ValueError("Correct + wrong can't be more than attempted")
    if total_questions is not None and attempted > total_questions:
        raise ValueError("Attempted can't be more than the total number of questions")


class MockTestCreate(BaseModel):
    name: Name
    date: str  # YYYY-MM-DD
    exam_id: str | None = None
    total_marks: Marks
    scored_marks: Marks  # can be negative because of negative marking
    total_questions: int | None = Field(default=None, ge=1, le=1000)
    attempted: Count
    correct: Count
    wrong: Count
    time_taken_min: int | None = Field(default=None, ge=1, le=600)
    weak_subject_ids: list[str] = Field(default_factory=list, max_length=MAX_WEAK_SUBJECTS)
    notes: Notes = ""

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)

    @field_validator("weak_subject_ids")
    @classmethod
    def _unique(cls, v):
        return list(dict.fromkeys(v))  # drop duplicates, keep the order

    @model_validator(mode="after")
    def _numbers(self):
        check_numbers(self.total_marks, self.scored_marks, self.total_questions, self.attempted, self.correct, self.wrong)
        return self


class MockTestUpdate(BaseModel):
    """Every field is optional: send only what changed. null clears exam_id, total_questions and time_taken_min."""

    name: Name | None = None
    date: str | None = None
    exam_id: str | None = None
    total_marks: Marks | None = None
    scored_marks: Marks | None = None
    total_questions: int | None = Field(default=None, ge=1, le=1000)
    attempted: Count | None = None
    correct: Count | None = None
    wrong: Count | None = None
    time_taken_min: int | None = Field(default=None, ge=1, le=600)
    weak_subject_ids: list[str] | None = Field(default=None, max_length=MAX_WEAK_SUBJECTS)
    notes: Notes | None = None

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)

    @field_validator("weak_subject_ids")
    @classmethod
    def _unique(cls, v):
        return list(dict.fromkeys(v)) if v is not None else v


class SubjectRef(BaseModel):
    id: str
    name: str


class MockTestOut(BaseModel):
    id: str
    name: str
    date: str
    exam_id: str | None = None
    exam_name: str | None = None
    total_marks: float
    scored_marks: float
    total_questions: int | None = None
    attempted: int
    correct: int
    wrong: int
    unattempted: int | None = None  # total_questions - attempted, when total_questions is known
    time_taken_min: int | None = None
    weak_subjects: list[SubjectRef]
    notes: str
    score_percent: float  # scored / total, 1 decimal
    accuracy_percent: float | None = None  # correct / attempted, 1 decimal; null when nothing was attempted
    created_at: datetime
    updated_at: datetime


class MockTestList(BaseModel):
    items: list[MockTestOut]
    total: int


class TrendPoint(BaseModel):
    id: str
    name: str
    date: str
    score_percent: float
    accuracy_percent: float | None = None


class WeakSubjectCount(BaseModel):
    id: str
    name: str
    count: int  # in how many tests this subject was marked weak


class MockTestSummary(BaseModel):
    count: int
    average_score_percent: float | None = None
    best: TrendPoint | None = None
    latest: TrendPoint | None = None
    average_accuracy_percent: float | None = None
    trend: list[TrendPoint]  # the last 20 tests, oldest first
    weak_subjects: list[WeakSubjectCount]  # most frequent first


# ---------- calculated numbers (never stored) ----------
def score_percent(doc: dict) -> float:
    return round(doc["scored_marks"] * 100 / doc["total_marks"], 1)


def accuracy_percent(doc: dict) -> float | None:
    return round(doc["correct"] * 100 / doc["attempted"], 1) if doc["attempted"] else None


def mock_test_to_out(doc: dict, exam_name: str | None, subject_names: dict) -> MockTestOut:
    tq = doc.get("total_questions")
    return MockTestOut(
        id=str(doc["_id"]),
        name=doc["name"],
        date=doc["date"],
        exam_id=str(doc["exam_id"]) if doc.get("exam_id") else None,
        exam_name=exam_name if doc.get("exam_id") else None,
        total_marks=doc["total_marks"],
        scored_marks=doc["scored_marks"],
        total_questions=tq,
        attempted=doc["attempted"],
        correct=doc["correct"],
        wrong=doc["wrong"],
        unattempted=tq - doc["attempted"] if tq is not None else None,
        time_taken_min=doc.get("time_taken_min"),
        weak_subjects=[
            SubjectRef(id=str(s), name=subject_names[s]) for s in doc.get("weak_subject_ids", []) if s in subject_names
        ],
        notes=doc.get("notes", ""),
        score_percent=score_percent(doc),
        accuracy_percent=accuracy_percent(doc),
        created_at=as_utc(doc["created_at"]),
        updated_at=as_utc(doc["updated_at"]),
    )


def trend_point(doc: dict) -> TrendPoint:
    return TrendPoint(
        id=str(doc["_id"]),
        name=doc["name"],
        date=doc["date"],
        score_percent=score_percent(doc),
        accuracy_percent=accuracy_percent(doc),
    )
