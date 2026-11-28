from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.core.tags import clean_tags
from app.core.timeutil import as_utc, check_date_str
from app.core.urls import check_url

# Limits keep us far below the free 512 MB Atlas storage (at most ~2 KB per entry).
MAX_ENTRIES_PER_USER = 10_000
MAX_SUMMARY_CHARS = 2000

# A fixed list keeps the filters tidy. Tags cover anything finer.
Category = Literal[
    "polity",  # Polity & Governance
    "economy",  # Economy
    "ir",  # International Relations
    "environment",  # Environment & Ecology
    "sci_tech",  # Science & Tech
    "history_culture",  # History & Culture
    "geography",  # Geography
    "social",  # Social Issues
    "security",  # Security & Defence
    "schemes",  # Schemes & Policies
    "reports",  # Reports & Indices
    "awards_sports",  # Awards & Sports
    "other",
]

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_SUMMARY_CHARS)]


class CurrentAffairCreate(BaseModel):
    date: str  # the day of the news, "YYYY-MM-DD"
    title: Title
    summary: Summary = ""  # plain text; line breaks are kept
    category: Category
    tags: list[str] = Field(default_factory=list, max_length=30)
    source_url: str | None = None  # http(s) only
    linked_topic_id: str | None = None

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)

    @field_validator("source_url")
    @classmethod
    def _url(cls, v):
        return check_url(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v)


class CurrentAffairUpdate(BaseModel):
    """Every field is optional: send only what changed. null (or "") clears source_url; null unlinks the topic."""

    date: str | None = None
    title: Title | None = None
    summary: Summary | None = None
    category: Category | None = None
    tags: list[str] | None = Field(default=None, max_length=30)
    source_url: str | None = None
    linked_topic_id: str | None = None

    @field_validator("date")
    @classmethod
    def _date(cls, v):
        return check_date_str(v)

    @field_validator("source_url")
    @classmethod
    def _url(cls, v):
        return check_url(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v) if v is not None else v


class CurrentAffairOut(BaseModel):
    id: str
    date: str
    title: str
    summary: str
    category: Category
    tags: list[str]
    source_url: str | None = None
    linked_topic_id: str | None = None
    topic_name: str | None = None
    subject_id: str | None = None  # the linked topic's subject
    subject_name: str | None = None
    created_at: datetime
    updated_at: datetime


class CurrentAffairList(BaseModel):
    items: list[CurrentAffairOut]
    total: int


def current_affair_to_out(doc: dict, topic: dict | None = None, subject_name: str | None = None) -> CurrentAffairOut:
    """`topic` is the linked topic document (name and subject_id), if it still exists."""
    return CurrentAffairOut(
        id=str(doc["_id"]),
        date=doc["date"],
        title=doc["title"],
        summary=doc.get("summary", ""),
        category=doc.get("category", "other"),
        tags=doc.get("tags", []),
        source_url=doc.get("source_url"),
        linked_topic_id=str(doc["linked_topic_id"]) if doc.get("linked_topic_id") and topic else None,
        topic_name=topic["name"] if topic else None,
        subject_id=str(topic["subject_id"]) if topic else None,
        subject_name=subject_name if topic else None,
        created_at=as_utc(doc["created_at"]),
        updated_at=as_utc(doc["updated_at"]),
    )
