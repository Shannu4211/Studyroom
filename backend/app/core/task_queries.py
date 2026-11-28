from app.schemas.tasks import TaskOut, task_sort_key, task_to_out


async def tasks_to_out(db, user_id, docs: list[dict]) -> list[TaskOut]:
    """Sort task documents and turn them into responses, with the linked topic's name.

    One extra query finds all topic names at once (no query per task).
    """
    docs = sorted(docs, key=task_sort_key)
    topic_ids = list({d["topic_id"] for d in docs if d.get("topic_id")})
    names: dict = {}
    if topic_ids:
        rows = await db.topics.find({"user_id": user_id, "_id": {"$in": topic_ids}}, {"name": 1}).to_list()
        names = {r["_id"]: r["name"] for r in rows}
    return [task_to_out(d, names.get(d.get("topic_id"))) for d in docs]
