"""The exam library: ready-made syllabi of popular central government exams.

Each exam is one JSON file in `app/catalog/` (shipped with the code, not stored in MongoDB), so:
- it costs nothing in the free 512 MB database,
- every syllabus change is reviewed in git like any other code change,
- a typo in a file stops the server at start-up with a clear message, instead of a broken page later.

A user "adds" a library exam to copy it into their own exams (see routes/catalog.py).
To update a syllabus: edit the file, raise its `version` by 1 and set `last_verified` to today.
"""
import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, ValidationError, field_validator, model_validator

CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalog"

# Same limits as a user's own syllabus (routes/syllabus.py), so a copy always fits.
MAX_SUBJECTS = 50
MAX_TOPICS = 500

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=60)]

Category = Literal["civil_services", "defence", "ssc", "banking", "railways"]

CATEGORY_LABELS: dict[str, str] = {
    "civil_services": "Civil Services",
    "defence": "Defence",
    "ssc": "SSC",
    "banking": "Banking",
    "railways": "Railways",
}


class Paper(BaseModel):
    name: Text
    questions: int | None = None  # None = descriptive paper, or not fixed
    marks: int | None = None
    duration_min: int | None = None
    negative: str | None = None  # e.g. "1/3 of the marks", "0.25", "None"


class Stage(BaseModel):
    name: Text
    qualifying: bool = False  # True = marks don't count in the final merit
    papers: list[Paper] = Field(default_factory=list)
    note: LongText | None = None


class Material(BaseModel):
    """Free official study material for one topic, e.g. an NCERT chapter PDF.
    Only official, free and legal sources (see tests/test_catalog.py for the allowed sites)."""

    topic: Text  # one of the subject's topics, spelled exactly the same
    title: Text  # e.g. "NCERT Class 10 Maths, Ch 6: Triangles"
    url: Text

    @field_validator("url")
    @classmethod
    def _https_only(cls, v):
        if not v.startswith("https://"):
            raise ValueError("links must start with https://")
        return v


Priority = Literal["high", "medium", "low"]


class Subject(BaseModel):
    name: Text
    stage: Text | None = None  # which stage this subject belongs to, e.g. "Prelims"
    topics: list[Text] = Field(min_length=1, max_length=MAX_TOPICS)
    materials: list[Material] = Field(default_factory=list, max_length=500)
    # Suggested priorities, from how often a topic came up in past papers (our judgement, shown
    # to users as "suggested"). Topics in neither list are Medium. If BOTH lists are empty, the
    # subject has no suggestions at all (not researched yet), so its topics get no tag.
    high_priority: list[Text] = Field(default_factory=list, max_length=MAX_TOPICS)
    low_priority: list[Text] = Field(default_factory=list, max_length=MAX_TOPICS)

    @field_validator("topics")
    @classmethod
    def _unique_topics(cls, topics):
        seen = set()
        for t in topics:
            if t.casefold() in seen:
                raise ValueError(f'topic "{t}" is listed twice')
            seen.add(t.casefold())
        return topics

    @model_validator(mode="after")
    def _materials_match_topics(self):
        names = set(self.topics)
        for m in self.materials:
            if m.topic not in names:
                raise ValueError(f'study material "{m.title}": topic "{m.topic}" is not in subject "{self.name}"')
        for label, listed in (("high_priority", self.high_priority), ("low_priority", self.low_priority)):
            for t in listed:
                if t not in names:
                    raise ValueError(f'{label}: topic "{t}" is not in subject "{self.name}"')
            if len(set(listed)) != len(listed):
                raise ValueError(f'{label} of subject "{self.name}" lists a topic twice')
        both = set(self.high_priority) & set(self.low_priority)
        if both:
            raise ValueError(f'topic "{sorted(both)[0]}" is both high and low priority in subject "{self.name}"')
        return self

    def suggested_priority(self, topic: str) -> Priority | None:
        """The suggested priority of one topic, or None if this subject has no suggestions."""
        if not self.high_priority and not self.low_priority:
            return None
        if topic in self.high_priority:
            return "high"
        if topic in self.low_priority:
            return "low"
        return "medium"


def _https(v):
    if v is not None and not v.startswith("https://"):
        raise ValueError("links must start with https://")
    return v


Year = Annotated[int, Field(ge=1990, le=2100)]


class PatternChange(BaseModel):
    """One change to the exam pattern, e.g. "2015: CSAT became qualifying (33%)".
    Facts from the official notices, written in our own words."""

    year: Year  # the exam year it first applied to
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    details: LongText
    source_url: Text | None = None  # the official notice, if we found one

    @field_validator("source_url")
    @classmethod
    def _https_only(cls, v):
        return _https(v)


class PastPaper(BaseModel):
    """An official, free copy of a past question paper (only where the exam body publishes them).
    `stage` and `paper` name the paper in this exam's pattern, so "Log my score" knows its marks."""

    year: Year
    stage: Text  # one of the exam's stage names, spelled exactly the same
    paper: Text | None = None  # one of that stage's paper names (None = the whole stage)
    title: Text  # e.g. "Prelims 2024: General Studies Paper I"
    url: Text

    @field_validator("url")
    @classmethod
    def _https_only(cls, v):
        return _https(v)


class TopicRef(BaseModel):
    subject: Text
    topic: Text


class TopicRename(BaseModel):
    subject: Text
    old: Text
    new: Text


class ChangeLogEntry(BaseModel):
    """What changed in one new version of an exam's syllabus (update #22).

    Users who added the exam earlier see these changes and choose which to apply to their copy.
    Write a rename as `renamed` (not removed + added): the user's progress on the topic is kept.
    """

    version: int = Field(ge=2)
    date: str  # "YYYY-MM-DD"
    summary: LongText  # e.g. "SSC CGL 2026 notice: Paper III (Finance & Economics) is back for AAO posts."
    added: list[TopicRef] = Field(default_factory=list, max_length=MAX_TOPICS)
    removed: list[TopicRef] = Field(default_factory=list, max_length=MAX_TOPICS)
    renamed: list[TopicRename] = Field(default_factory=list, max_length=MAX_TOPICS)

    @field_validator("date")
    @classmethod
    def _check_date(cls, v):
        date.fromisoformat(v)
        return v


BookLevel = Literal["beginner", "intermediate", "experienced"]


class Book(BaseModel):
    """A recommended book. No links: we suggest books, we don't sell or host them."""

    title: Text
    author: Text  # author, or the publisher when a book has no single author (e.g. "NCERT", "Arihant")
    level: BookLevel
    subject: Text | None = None  # one of the exam's subject names; None = useful for the whole exam
    why: LongText  # one line: what it's good for
    # A FREE and LEGAL copy only: official government / publisher pages (NCERT, RBI, UPSC...).
    # Never a link to a pirated PDF. Paid books simply have no url.
    url: Text | None = None

    @field_validator("url")
    @classmethod
    def _https_only(cls, v):
        if v is not None and not v.startswith("https://"):
            raise ValueError("links must start with https://")
        return v

    @property
    def key(self) -> str:
        """Identifies the book across all exams (Lucent's GK is one book, whichever exam recommends it).
        Stored on the saved resource as `book_key`, so a book is never saved twice."""
        return f"{self.title}|{self.author}".casefold()


class CatalogExam(BaseModel):
    id: Slug
    name: Text
    short_name: Text
    category: Category
    conducting_body: Text
    description: LongText
    eligibility: LongText
    official_url: Text
    syllabus_url: Text | None = None  # the official notification / syllabus PDF
    source_note: LongText | None = None  # where the data came from, and what to double-check
    last_verified: str  # "YYYY-MM-DD"
    version: int = Field(ge=1)
    stages: list[Stage] = Field(min_length=1)
    subjects: list[Subject] = Field(min_length=1, max_length=MAX_SUBJECTS)
    books: list[Book] = Field(default_factory=list, max_length=100)
    pattern_history: list[PatternChange] = Field(default_factory=list, max_length=30)
    past_papers: list[PastPaper] = Field(default_factory=list, max_length=200)
    # One entry for every version after the first (2, 3, ...): what changed in it.
    changelog: list[ChangeLogEntry] = Field(default_factory=list, max_length=100)

    @field_validator("last_verified")
    @classmethod
    def _check_date(cls, v):
        date.fromisoformat(v)  # raises ValueError on a bad date
        return v

    @field_validator("official_url", "syllabus_url")
    @classmethod
    def _https_only(cls, v):
        if v is not None and not v.startswith("https://"):
            raise ValueError("links must start with https://")
        return v

    @model_validator(mode="after")
    def _unique_subjects(self):
        seen = set()
        for s in self.subjects:
            if s.name.casefold() in seen:
                raise ValueError(f'subject "{s.name}" is listed twice')
            seen.add(s.name.casefold())
        # A book's subject must be spelled exactly like one of the exam's subjects,
        # so the app can show it under that subject.
        names = {s.name for s in self.subjects}
        books = set()
        for b in self.books:
            if b.subject is not None and b.subject not in names:
                raise ValueError(f'book "{b.title}": subject "{b.subject}" is not one of this exam\'s subjects')
            key = (b.title.casefold(), b.level)
            if key in books:
                raise ValueError(f'book "{b.title}" is listed twice at the {b.level} level')
            books.add(key)
        # A past paper must point at a real stage (and paper) of this exam, and not be listed twice.
        stages = {st.name: {pp.name for pp in st.papers} for st in self.stages}
        seen_urls = set()
        for pp in self.past_papers:
            if pp.stage not in stages:
                raise ValueError(f'past paper "{pp.title}": stage "{pp.stage}" is not one of this exam\'s stages')
            if pp.paper is not None and pp.paper not in stages[pp.stage]:
                raise ValueError(f'past paper "{pp.title}": paper "{pp.paper}" is not in stage "{pp.stage}"')
            if pp.url in seen_urls:
                raise ValueError(f'past paper "{pp.title}": link listed twice')
            seen_urls.add(pp.url)
        # Raising `version` without saying what changed would leave users with an unexplained notice.
        logged = sorted(c.version for c in self.changelog)
        if logged != list(range(2, self.version + 1)):
            raise ValueError(
                f"changelog must have exactly one entry for each version from 2 to {self.version} "
                f"(found versions {logged or 'none'})"
            )
        # The newest entry describes the file as it is now.
        if self.changelog:
            latest = max(self.changelog, key=lambda c: c.version)
            topics = {(s.name, t) for s in self.subjects for t in s.topics}
            for ref in latest.added:
                if (ref.subject, ref.topic) not in topics:
                    raise ValueError(f'changelog v{latest.version}: added topic "{ref.topic}" is not in subject "{ref.subject}"')
            for ref in latest.removed:
                if (ref.subject, ref.topic) in topics:
                    raise ValueError(f'changelog v{latest.version}: removed topic "{ref.topic}" is still in subject "{ref.subject}"')
            for r in latest.renamed:
                if (r.subject, r.new) not in topics:
                    raise ValueError(f'changelog v{latest.version}: renamed topic "{r.new}" is not in subject "{r.subject}"')
        return self

    @property
    def topic_count(self) -> int:
        return sum(len(s.topics) for s in self.subjects)


class CatalogError(RuntimeError):
    """A catalog file is broken. The message names the file and the problem."""


def load_catalog(directory: Path = CATALOG_DIR) -> dict[str, CatalogExam]:
    """Read and check every `*.json` file in the folder. Returns {id: exam}, in file-name order."""
    exams: dict[str, CatalogExam] = {}
    for path in sorted(directory.glob("*.json")):
        try:
            exam = CatalogExam.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise CatalogError(f"Exam library file {path.name} is invalid: {exc}") from exc
        if exam.id != path.stem:
            raise CatalogError(f'Exam library file {path.name}: "id" must be "{path.stem}" (the file name)')
        exams[exam.id] = exam
    return exams


@lru_cache(maxsize=1)
def get_catalog() -> dict[str, CatalogExam]:
    """The library, read once and then kept in memory (it's small: a few hundred KB)."""
    return load_catalog()
