"""What to study next (update #20): up to 5 suggestions for the Dashboard, each with its reason.

Worked out on every Dashboard request from data the user already has (no background jobs, nothing
stored). The suggestions come from, in this order:
1. revise   - topics whose revision is overdue or due today (at most 2),
2. weak     - the weakest subject in your recent mock tests (marks per subject), and a topic in it,
3. stalled  - a topic left "in progress" for more than a week,
4. high     - High-priority topics you haven't started, in your nearest exam.
A topic is suggested at most once. Every query filters by user_id.
"""
from datetime import date, datetime, time, timedelta, timezone

from app.core.priority import effective_priority, library_subjects
from app.schemas.dashboard import NextStep

MAX_STEPS = 5
MAX_REVISE = 2
MOCKS_LOOKED_AT = 5  # the latest mock tests used for "weak subject"
WEAK_PERCENT = 50  # a subject averaging below this is "weak"
STALLED_DAYS = 7
PRIORITY_RANK = {"high": 0, "medium": 1, None: 1, "low": 2}


def _days(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'}"


async def _weakest_subject(db, uid) -> tuple | None:
    """(subject _id, average %, number of tests) of the weakest subject in the latest mock tests, or None."""
    tests = (
        await db.mock_tests.find({"user_id": uid, "sections": {"$elemMatch": {"subject_id": {"$ne": None}}}}, {"sections": 1})
        .sort([("date", -1), ("_id", -1)])
        .limit(MOCKS_LOOKED_AT)
        .to_list(MOCKS_LOOKED_AT)
    )
    scored: dict = {}  # subject _id -> [scored total, marks total, tests]
    for t in tests:
        for s in t.get("sections", []):
            if s.get("subject_id"):
                row = scored.setdefault(s["subject_id"], [0.0, 0.0, 0])
                row[0] += s["scored_marks"]
                row[1] += s["total_marks"]
                row[2] += 1
    averages = [(sid, round(sc * 100 / tot), n) for sid, (sc, tot, n) in scored.items() if tot > 0]
    weak = [a for a in averages if a[1] < WEAK_PERCENT]
    return min(weak, key=lambda a: a[1]) if weak else None


async def next_steps(db, user: dict, today: str, exams: list[dict]) -> list[NextStep]:
    """`exams` = the user's exam documents, the one to focus on first (nearest upcoming date)."""
    uid = user["_id"]
    today_date = date.fromisoformat(today)
    picks: list[tuple[dict, str, str]] = []  # (topic, kind, reason)
    used = set()

    def add(topic: dict, kind: str, reason: str) -> None:
        if topic["_id"] not in used and len(picks) < MAX_STEPS:
            used.add(topic["_id"])
            picks.append((topic, kind, reason))

    # 1. Revisions due ("YYYY-MM-DD" strings compare like dates)
    due = (
        await db.topics.find({"user_id": uid, "next_revision_at": {"$ne": None, "$lte": today}})
        .sort([("next_revision_at", 1), ("_id", 1)])
        .limit(MAX_REVISE)
        .to_list(MAX_REVISE)
    )
    for t in due:
        late = (today_date - date.fromisoformat(t["next_revision_at"])).days
        add(t, "revise", "Revision due today" if late == 0 else f"Revision overdue by {_days(late)}")

    # 2. Weakest subject in recent mock tests -> its most useful unfinished topic
    weakest = await _weakest_subject(db, uid)
    if weakest:
        subject_id, percent, tests = weakest
        subject = await db.subjects.find_one({"_id": subject_id, "user_id": uid})
        if subject:
            topics = await db.topics.find({"user_id": uid, "subject_id": subject_id, "status": {"$ne": "done"}}).to_list()
            library = (await library_subjects(db, user, [subject]))[subject_id]
            # In progress first (finish what you started), then High priority, then syllabus order.
            topics.sort(key=lambda t: (t["status"] != "in_progress", PRIORITY_RANK[effective_priority(t, library)], t.get("order", 0)))
            if topics:
                add(topics[0], "weak", f"{subject['name']} averaged {percent}% in your last {tests} mock test{'' if tests == 1 else 's'}")

    # 3. Left "in progress" for more than a week
    week_ago = datetime.combine(today_date - timedelta(days=STALLED_DAYS), time.min, tzinfo=timezone.utc)
    stalled = (
        await db.topics.find({"user_id": uid, "status": "in_progress", "last_studied_at": {"$lt": week_ago}})
        .sort("last_studied_at", 1)
        .limit(1)
        .to_list(1)
    )
    for t in stalled:
        last = t["last_studied_at"]
        last = last.replace(tzinfo=timezone.utc) if last.tzinfo is None else last
        add(t, "stalled", f"In progress, not touched for {_days((today_date - last.date()).days)}")

    # 4. High priority, not started, in the exam to focus on
    if exams and len(picks) < MAX_STEPS:
        exam = exams[0]
        subjects = await db.subjects.find({"user_id": uid, "exam_id": exam["_id"]}).sort("order", 1).to_list()
        libraries = await library_subjects(db, user, subjects)
        subject_order = {s["_id"]: i for i, s in enumerate(subjects)}
        fresh = await db.topics.find({"user_id": uid, "exam_id": exam["_id"], "status": "not_started"}).to_list()
        high = [t for t in fresh if effective_priority(t, libraries.get(t["subject_id"])) == "high"]
        high.sort(key=lambda t: (subject_order.get(t["subject_id"], 0), t.get("order", 0)))
        when = ""
        if exam.get("exam_date"):
            left = (date.fromisoformat(exam["exam_date"]) - today_date).days
            when = f" · exam in {_days(left)}" if left > 0 else (" · exam today" if left == 0 else "")
        for t in high:
            add(t, "high", f"High priority, not started{when}")

    return await _to_out(db, uid, picks)


async def _to_out(db, uid, picks) -> list[NextStep]:
    """Add the subject and exam names (one query each)."""
    subject_ids = list({t["subject_id"] for t, _, _ in picks})
    exam_ids = list({t["exam_id"] for t, _, _ in picks})
    subjects = {s["_id"]: s["name"] for s in await db.subjects.find({"user_id": uid, "_id": {"$in": subject_ids}}, {"name": 1}).to_list()}
    exams = {e["_id"]: e["name"] for e in await db.exams.find({"user_id": uid, "_id": {"$in": exam_ids}}, {"name": 1}).to_list()}
    return [
        NextStep(
            kind=kind,
            reason=reason,
            topic_id=str(t["_id"]),
            topic_name=t["name"],
            subject_name=subjects.get(t["subject_id"], ""),
            exam_id=str(t["exam_id"]),
            exam_name=exams.get(t["exam_id"], ""),
        )
        for t, kind, reason in picks
    ]
