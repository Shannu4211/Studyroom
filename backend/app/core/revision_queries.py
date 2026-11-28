from app.core.revision import TOTAL_REVISIONS, as_date_str, days_between
from app.schemas.revisions import RevisionItem


async def revision_items(db, user_id, topics: list[dict], today: str) -> list[RevisionItem]:
    """Turn scheduled topic documents into revision items, with subject and exam names.

    Names are found with one query per collection (not one per topic).
    Used by the revision page and by the dashboard.
    """
    subject_ids = list({t["subject_id"] for t in topics})
    exam_ids = list({t["exam_id"] for t in topics})
    subjects: dict = {}
    exams: dict = {}
    if subject_ids:
        rows = await db.subjects.find({"user_id": user_id, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()
        subjects = {r["_id"]: r["name"] for r in rows}
    if exam_ids:
        rows = await db.exams.find({"user_id": user_id, "_id": {"$in": exam_ids}}, {"name": 1}).to_list()
        exams = {r["_id"]: r["name"] for r in rows}

    items = []
    for t in topics:
        due = as_date_str(t.get("next_revision_at"))
        if due is None:
            continue
        stage = min(t.get("revision_stage", 0), TOTAL_REVISIONS - 1)
        items.append(
            RevisionItem(
                topic_id=str(t["_id"]),
                topic_name=t["name"],
                subject_id=str(t["subject_id"]),
                subject_name=subjects.get(t["subject_id"]),
                exam_id=str(t["exam_id"]),
                exam_name=exams.get(t["exam_id"]),
                due_date=due,
                days=days_between(today, due),
                revision_number=stage + 1,
                total_revisions=TOTAL_REVISIONS,
            )
        )
    return items
