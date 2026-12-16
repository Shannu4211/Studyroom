"""Syllabus updates for exams added from the library (update #22).

When a library exam gets a new version, users who added an older version see what changed and pick
what to apply to their own copy. Nothing changes on its own: they choose, or dismiss the notice.

Two steps:
1. `pending_changes` (pure, no database): combine the changelog entries newer than the user's version
   into one list of added / removed / renamed topics, e.g. "added in v2, removed in v3" = nothing.
2. `changes_for_user`: keep only what affects THIS user's copy, matched by name (ignoring case):
   - added:   only topics they don't already have (maybe they added it by hand),
   - removed: only topics they still have (maybe they deleted it already),
   - renamed: only when they have the old name and not the new one.
"""
from dataclasses import dataclass, field

from app.core.catalog import CatalogExam


@dataclass
class Pending:
    added: list[tuple[str, str]] = field(default_factory=list)  # (subject, topic)
    removed: list[tuple[str, str]] = field(default_factory=list)  # (subject, topic)
    renamed: dict[tuple[str, str], str] = field(default_factory=dict)  # (subject, old name) -> new name


def pending_changes(exam: CatalogExam, from_version: int) -> Pending:
    """Everything that changed after `from_version`, combined, in the order it happened."""
    added: dict[tuple[str, str], None] = {}  # a dict keeps the order and has no duplicates
    removed: dict[tuple[str, str], None] = {}
    renamed: dict[tuple[str, str], str] = {}  # (subject, name in the user's copy) -> latest name
    for entry in sorted(exam.changelog, key=lambda c: c.version):
        if entry.version <= from_version:
            continue
        for ref in entry.added:
            key = (ref.subject, ref.topic)
            if key in removed:  # removed earlier, back now: the user still has it, nothing to do
                del removed[key]
            else:
                added[key] = None
        for ref in entry.removed:
            key = (ref.subject, ref.topic)
            if key in added:  # added and removed again after the user's version: never reached them
                del added[key]
                continue
            original = next((old for (s, old), new in renamed.items() if s == ref.subject and new == ref.topic), None)
            if original is not None:  # renamed, then removed: remove it under the user's name
                del renamed[(ref.subject, original)]
                key = (ref.subject, original)
            removed[key] = None
        for r in entry.renamed:
            old_key, new_key = (r.subject, r.old), (r.subject, r.new)
            if old_key in added:  # added after the user's version, then renamed: just add the new name
                del added[old_key]
                added[new_key] = None
                continue
            original = next((old for (s, old), new in renamed.items() if s == r.subject and new == r.old), None)
            renamed[(r.subject, original if original is not None else r.old)] = r.new

    # Keep only what still matches the file as it is now (a safety net for unusual change chains).
    current = {(s.name, t) for s in exam.subjects for t in s.topics}
    return Pending(
        added=[k for k in added if k in current],
        removed=[k for k in removed if k not in current],
        renamed={k: new for k, new in renamed.items() if (k[0], new) in current},
    )


def _fold(text: str) -> str:
    return text.strip().casefold()


async def changes_for_user(db, user: dict, exam_doc: dict, source: CatalogExam) -> dict:
    """The pending changes that affect this user's copy, ready for the API.

    Returns {"added": [...], "removed": [...], "renamed": [...]} where each removed / renamed item
    also carries the user's topic document (`topic`) so the caller can change it.
    """
    pending = pending_changes(source, exam_doc.get("catalog_version") or 1)
    uid = user["_id"]
    subjects = await db.subjects.find({"user_id": uid, "exam_id": exam_doc["_id"]}).to_list()
    subject_by_name = {_fold(s["name"]): s for s in subjects}
    topics = await db.topics.find({"user_id": uid, "exam_id": exam_doc["_id"]}).to_list()
    # (subject _id, folded topic name) -> the first such topic (names aren't unique if typed twice)
    topic_by_name: dict = {}
    for t in sorted(topics, key=lambda t: t.get("order", 0)):
        topic_by_name.setdefault((t["subject_id"], _fold(t["name"])), t)

    def find(subject: str, topic: str):
        s = subject_by_name.get(_fold(subject))
        return topic_by_name.get((s["_id"], _fold(topic))) if s else None

    added = [
        {"subject": s, "topic": t, "new_subject": _fold(s) not in subject_by_name}
        for s, t in pending.added
        if find(s, t) is None
    ]
    removed = [{"subject": s, "topic": t, "doc": doc} for s, t in pending.removed if (doc := find(s, t)) is not None]
    renamed = [
        {"subject": s, "old": old, "new": new, "doc": doc}
        for (s, old), new in pending.renamed.items()
        if (doc := find(s, old)) is not None and find(s, new) is None
    ]
    return {"added": added, "removed": removed, "renamed": renamed, "subjects": subject_by_name}
