import html
import re
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.core.tags import clean_tags
from app.core.timeutil import as_utc

# Limits keep notes small so we stay far below the free 512 MB Atlas storage.
MAX_CONTENT_CHARS = 50_000  # HTML from the editor. A full page of notes is only ~5–10 KB.
MAX_NOTES_PER_USER = 1000
EXCERPT_CHARS = 150

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Content = Annotated[str, Field(max_length=MAX_CONTENT_CHARS)]


def make_excerpt(content_html: str) -> str:
    """Plain-text preview of the note, so the list never has to send the full content."""
    text = re.sub(r"<[^>]*>", " ", content_html)  # drop tags
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    return text[:EXCERPT_CHARS]


class NoteCreate(BaseModel):
    title: Title = "Untitled"
    content: Content = ""
    subject_id: str | None = None
    topic_id: str | None = None  # if set, the subject is filled in automatically
    tags: list[str] = Field(default_factory=list, max_length=30)
    pinned: bool = False

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v)


class NoteUpdate(BaseModel):
    """Every field is optional: send only what changed (autosave does this)."""

    title: Title | None = None
    content: Content | None = None
    subject_id: str | None = None  # send null to unlink
    topic_id: str | None = None  # send null to unlink
    tags: list[str] | None = Field(default=None, max_length=30)
    pinned: bool | None = None

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return clean_tags(v) if v is not None else v


class NoteListItem(BaseModel):
    """Short version for lists: no full content."""

    id: str
    title: str
    excerpt: str
    subject_id: str | None = None
    topic_id: str | None = None
    tags: list[str]
    pinned: bool
    created_at: datetime
    updated_at: datetime


class NoteOut(NoteListItem):
    content: str


class NoteList(BaseModel):
    items: list[NoteListItem]
    total: int


def _fields(doc: dict) -> dict:
    return dict(
        id=str(doc["_id"]),
        title=doc["title"],
        excerpt=doc.get("excerpt", ""),
        subject_id=str(doc["subject_id"]) if doc.get("subject_id") else None,
        topic_id=str(doc["topic_id"]) if doc.get("topic_id") else None,
        tags=doc.get("tags", []),
        pinned=doc.get("pinned", False),
        created_at=as_utc(doc["created_at"]),
        updated_at=as_utc(doc["updated_at"]),
    )


def note_to_list_item(doc: dict) -> NoteListItem:
    return NoteListItem(**_fields(doc))


def note_to_out(doc: dict) -> NoteOut:
    return NoteOut(**_fields(doc), content=doc.get("content", ""))
