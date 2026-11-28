from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.core.tags import clean_tags
from app.core.timeutil import as_utc
from app.core.urls import check_url

# Links only, never files. Limits keep us far below the free 512 MB Atlas storage (~1 KB each).
MAX_RESOURCES_PER_USER = 2000
MAX_NOTE_CHARS = 500

ResourceType = Literal["pdf", "video", "website", "book", "other"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=MAX_NOTE_CHARS)]

NEED_LINK = "A link is needed (only a book can be saved without one)"


def _empty_to_none(value):
    return value or None


class ResourceCreate(BaseModel):
    title: Title
    url: str | None = None  # http(s) only. Optional for books.
    type: ResourceType = "website"
    note: Note | None = None  # e.g. "Chapters 1–5" or "watch 12:30–40:00"
    subject_id: str | None = None
    topic_id: str | None = None  # if set, the subject is filled in automatically
    tags: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("url")
    @classmethod
    def _url(cls, v):
        return check_url(v)

    @field_validator("note")
    @classmethod
    def _note(cls, v):
        return _empty_to_none(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v)

    @model_validator(mode="after")
    def _link_needed(self):
        if self.url is None and self.type != "book":
            raise ValueError(NEED_LINK)
        return self


class ResourceUpdate(BaseModel):
    """Every field is optional: send only what changed. null (or "") clears url / note; null unlinks subject / topic."""

    title: Title | None = None
    url: str | None = None
    type: ResourceType | None = None
    note: Note | None = None
    subject_id: str | None = None
    topic_id: str | None = None
    tags: list[str] | None = Field(default=None, max_length=30)

    @field_validator("url")
    @classmethod
    def _url(cls, v):
        return check_url(v)

    @field_validator("note")
    @classmethod
    def _note(cls, v):
        return _empty_to_none(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v) if v is not None else v


class ResourceOut(BaseModel):
    id: str
    title: str
    url: str | None = None
    type: ResourceType
    note: str | None = None
    subject_id: str | None = None
    subject_name: str | None = None
    topic_id: str | None = None
    topic_name: str | None = None
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class ResourceList(BaseModel):
    items: list[ResourceOut]
    total: int


def resource_to_out(doc: dict, topic_name: str | None = None, subject_name: str | None = None) -> ResourceOut:
    return ResourceOut(
        id=str(doc["_id"]),
        title=doc["title"],
        url=doc.get("url"),
        type=doc.get("type", "other"),
        note=doc.get("note"),
        subject_id=str(doc["subject_id"]) if doc.get("subject_id") else None,
        subject_name=subject_name if doc.get("subject_id") else None,
        topic_id=str(doc["topic_id"]) if doc.get("topic_id") else None,
        topic_name=topic_name if doc.get("topic_id") else None,
        tags=doc.get("tags", []),
        created_at=as_utc(doc["created_at"]),
        updated_at=as_utc(doc["updated_at"]),
    )
