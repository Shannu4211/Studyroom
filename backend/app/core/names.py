async def topic_and_subject_names(db, user_id, docs: list[dict]) -> tuple[dict, dict]:
    """Names of the topics and subjects that `docs` link to (fields topic_id and subject_id).

    One query per collection, not one per document. Returns ({topic_oid: name}, {subject_oid: name}).
    """
    topic_ids = list({d["topic_id"] for d in docs if d.get("topic_id")})
    subject_ids = list({d["subject_id"] for d in docs if d.get("subject_id")})
    topics: dict = {}
    subjects: dict = {}
    if topic_ids:
        rows = await db.topics.find({"user_id": user_id, "_id": {"$in": topic_ids}}, {"name": 1}).to_list()
        topics = {r["_id"]: r["name"] for r in rows}
    if subject_ids:
        rows = await db.subjects.find({"user_id": user_id, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()
        subjects = {r["_id"]: r["name"] for r in rows}
    return topics, subjects
