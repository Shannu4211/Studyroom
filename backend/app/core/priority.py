"""Topic priorities: High / Medium / Low.

A topic's priority comes from, in this order:
1. the user's own choice (stored on the topic as `priority`),
2. the exam library's suggestion, if the exam was added from the library (worked out here when
   topics are read, NOT stored, so exams added before this feature get suggestions too and no
   extra space is used in the database),
3. nothing (hand-made exams start with no tags).

The suggestion is found by name: library subject name -> library topic name. If the user renamed
a subject or topic, that one simply has no suggestion any more.
"""
from app.core.catalog import Subject, get_catalog
from app.schemas.syllabus import TopicOut, topic_to_out


async def _library_subject(db, user: dict, subject: dict) -> Subject | None:
    """The library subject this subject was copied from, or None for a hand-made one."""
    exam = await db.exams.find_one({"_id": subject["exam_id"], "user_id": user["_id"]}, {"catalog_id": 1})
    source = get_catalog().get((exam or {}).get("catalog_id"))
    if source is None:
        return None
    return next((s for s in source.subjects if s.name == subject["name"]), None)


async def library_subjects(db, user: dict, subjects: list[dict]) -> dict:
    """{subject _id: the library subject it was copied from, or None}, for many subjects at once."""
    exam_ids = list({s["exam_id"] for s in subjects})
    exams = await db.exams.find({"_id": {"$in": exam_ids}, "user_id": user["_id"]}, {"catalog_id": 1}).to_list()
    catalog = get_catalog()
    source_of = {e["_id"]: catalog.get(e.get("catalog_id")) for e in exams}
    out = {}
    for s in subjects:
        source = source_of.get(s["exam_id"])
        out[s["_id"]] = next((x for x in source.subjects if x.name == s["name"]), None) if source else None
    return out


def effective_priority(topic: dict, library: Subject | None) -> str | None:
    """The priority the user sees: their own choice, else the library's suggestion, else None."""
    if topic.get("priority"):
        return topic["priority"]
    return library.suggested_priority(topic["name"]) if library else None


async def pyq_counts(db, user: dict, topic_ids: list) -> dict:
    """{topic _id: number of the user's PYQs linked to it}, for the given topics only."""
    if not topic_ids:
        return {}
    cursor = await db.pyqs.aggregate(
        [
            {"$match": {"user_id": user["_id"], "topic_id": {"$in": topic_ids}}},
            {"$group": {"_id": "$topic_id", "n": {"$sum": 1}}},
        ]
    )
    rows = await cursor.to_list()
    return {r["_id"]: r["n"] for r in rows}


async def topics_out(db, user: dict, subject: dict, topics: list[dict]) -> list[TopicOut]:
    """Topics of ONE subject, each with its priority (own or suggested) and PYQ count."""
    library = await _library_subject(db, user, subject)
    counts = await pyq_counts(db, user, [t["_id"] for t in topics])
    return [
        topic_to_out(
            t,
            suggested=library.suggested_priority(t["name"]) if library else None,
            pyq_count=counts.get(t["_id"], 0),
        )
        for t in topics
    ]
