"""Readiness score per exam (update #21): one number out of 100, with its parts shown.

  syllabus  (weight 50)  topics done, weighted by priority: High 3, Medium / no tag 2, Low 1
  revision  (weight 20)  of the done topics, the share whose revision is not overdue
                         (fully revised topics count as up to date)
  mocks     (weight 30)  average score % of your latest 5 mock tests linked to this exam
                         (negative scores count as 0)

A part with no data (no done topics yet, no mock tests) is left out and the others are scaled up,
so a new user isn't shown a misleading 0. Worked out on request; nothing is stored.
Every query filters by user_id.
"""
from app.core.priority import effective_priority, library_subjects
from app.schemas.readiness import Readiness

WEIGHTS = {"syllabus": 50, "revision": 20, "mocks": 30}
PRIORITY_WEIGHT = {"high": 3, "medium": 2, None: 2, "low": 1}
MOCKS_USED = 5


def combine(parts: dict[str, int | None]) -> int | None:
    """Weighted average of the parts that have a value (pure function, easy to test)."""
    have = {k: v for k, v in parts.items() if v is not None}
    if not have:
        return None
    total_weight = sum(WEIGHTS[k] for k in have)
    return round(sum(WEIGHTS[k] * v for k, v in have.items()) / total_weight)


async def readiness_by_exam(db, user: dict, today: str, exam_ids: list) -> list[Readiness]:
    """Readiness of each exam in `exam_ids` (MongoDB ids of the user's own exams), in that order."""
    uid = user["_id"]
    if not exam_ids:
        return []
    subjects = await db.subjects.find({"user_id": uid, "exam_id": {"$in": exam_ids}}, {"name": 1, "exam_id": 1}).to_list()
    libraries = await library_subjects(db, user, subjects)
    fields = {"exam_id": 1, "subject_id": 1, "name": 1, "status": 1, "priority": 1, "next_revision_at": 1}
    topics = await db.topics.find({"user_id": uid, "exam_id": {"$in": exam_ids}}, fields).to_list()

    # Per exam: [weight done, weight total, done topics, done and up to date]
    sums = {e: [0, 0, 0, 0] for e in exam_ids}
    for t in topics:
        row = sums[t["exam_id"]]
        weight = PRIORITY_WEIGHT[effective_priority(t, libraries.get(t["subject_id"]))]
        row[1] += weight
        if t["status"] == "done":
            row[0] += weight
            row[2] += 1
            due = t.get("next_revision_at")
            # "YYYY-MM-DD" strings compare like dates. Due today still counts as up to date.
            if due is None or str(due)[:10] >= today:
                row[3] += 1

    # Latest mock tests per exam (newest first), only the numbers we need.
    tests = (
        await db.mock_tests.find(
            {"user_id": uid, "exam_id": {"$in": exam_ids}}, {"exam_id": 1, "total_marks": 1, "scored_marks": 1}
        )
        .sort([("date", -1), ("_id", -1)])
        .to_list()
    )
    mock_scores: dict = {e: [] for e in exam_ids}
    for m in tests:
        scores = mock_scores[m["exam_id"]]
        if len(scores) < MOCKS_USED and m["total_marks"] > 0:
            scores.append(max(0.0, min(100.0, m["scored_marks"] * 100 / m["total_marks"])))

    out = []
    for e in exam_ids:
        weight_done, weight_total, done, up_to_date = sums[e]
        if weight_total == 0:  # no topics: nothing to measure
            out.append(Readiness(exam_id=str(e)))
            continue
        scores = mock_scores[e]
        parts = {
            "syllabus": round(weight_done * 100 / weight_total),
            "revision": round(up_to_date * 100 / done) if done else None,
            "mocks": round(sum(scores) / len(scores)) if scores else None,
        }
        out.append(
            Readiness(
                exam_id=str(e),
                score=combine(parts),
                mock_tests=len(scores),
                missing=[k for k, v in parts.items() if v is None],
                **parts,
            )
        )
    return out
