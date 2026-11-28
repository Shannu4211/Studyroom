from app.schemas.syllabus import Progress, make_progress


async def progress_by(topics, user_id, field: str, match: dict | None = None) -> dict[object, Progress]:
    """Count total and done topics, grouped by `field` ("subject_id" or "exam_id").

    Calculated at query time, nothing is stored. Returns {group_id: Progress}.
    """
    pipeline = [
        {"$match": {"user_id": user_id, **(match or {})}},
        {
            "$group": {
                "_id": f"${field}",
                "total": {"$sum": 1},
                "done": {"$sum": {"$cond": [{"$eq": ["$status", "done"]}, 1, 0]}},
            }
        },
    ]
    cursor = await topics.aggregate(pipeline)
    rows = await cursor.to_list()
    return {r["_id"]: make_progress(r["total"], r["done"]) for r in rows}
