"""Download my data: everything a user saved, as one JSON file, and mock tests as a CSV file.

Atlas's free tier has no automatic backups, so this lets each user keep their own copy.
Only the logged-in user's data is included, and never the password hash.
"""
import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response

from app.core import ratelimit
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.user_data import PROFILE_FIELDS, USER_COLLECTIONS, plain
from app.schemas.mock_tests import accuracy_percent, score_percent

router = APIRouter(prefix="/api/export", tags=["export"])

EXPORT_VERSION = 1


def _check_rate(user: dict) -> None:
    key = str(user["_id"])
    if wait := ratelimit.export_by_user.retry_after(key):
        raise ratelimit.too_many(wait)
    ratelimit.export_by_user.hit(key)


def _download(body: bytes, filename: str, media_type: str) -> Response:
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
    )


def _safe_cell(value) -> str:
    """Spreadsheet programs run text that starts with = + - @ as a formula. Put a ' in front of
    such TEXT so opening the file can never run anything."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@router.get("")
async def export_all(user: dict = Depends(get_current_user)):
    """Everything you saved, in one JSON file."""
    _check_rate(user)
    db = get_db()
    data = {
        "app": "Virtual Study Room",
        "export_version": EXPORT_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "profile": plain({k: user.get(k) for k in PROFILE_FIELDS}),
    }
    for name in USER_COLLECTIONS:
        docs = await getattr(db, name).find({"user_id": user["_id"]}, {"user_id": 0}).to_list()
        data[name] = plain(docs)
    day = datetime.now(timezone.utc).date().isoformat()
    body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    return _download(body, f"studyroom-export-{day}.json", "application/json")


@router.get("/mock-tests.csv")
async def export_mock_tests_csv(user: dict = Depends(get_current_user)):
    """Your mock tests as a spreadsheet (opens in Excel or Google Sheets)."""
    _check_rate(user)
    db = get_db()
    tests = await db.mock_tests.find({"user_id": user["_id"]}).sort([("date", 1), ("created_at", 1)]).to_list()
    exam_ids = list({t["exam_id"] for t in tests if t.get("exam_id")})
    subject_ids = list({s for t in tests for s in t.get("weak_subject_ids", [])})
    exams = {e["_id"]: e["name"] for e in await db.exams.find({"user_id": user["_id"], "_id": {"$in": exam_ids}}).to_list()} if exam_ids else {}
    subjects = {s["_id"]: s["name"] for s in await db.subjects.find({"user_id": user["_id"], "_id": {"$in": subject_ids}}).to_list()} if subject_ids else {}

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["date", "name", "exam", "total_marks", "scored_marks", "score_percent", "total_questions",
                     "attempted", "correct", "wrong", "accuracy_percent", "time_taken_min", "weak_subjects", "notes"])
    for t in tests:
        writer.writerow([
            t["date"],
            _safe_cell(t["name"]),
            _safe_cell(exams.get(t.get("exam_id"), "")),
            t["total_marks"],
            t["scored_marks"],
            score_percent(t),
            t.get("total_questions") if t.get("total_questions") is not None else "",
            t["attempted"],
            t["correct"],
            t["wrong"],
            accuracy_percent(t) if accuracy_percent(t) is not None else "",
            t.get("time_taken_min") if t.get("time_taken_min") is not None else "",
            _safe_cell("; ".join(subjects[s] for s in t.get("weak_subject_ids", []) if s in subjects)),
            _safe_cell(t.get("notes", "")),
        ])
    day = datetime.now(timezone.utc).date().isoformat()
    # The BOM at the start makes Excel read Indian names and symbols (₹ etc.) correctly.
    body = ("\ufeff" + out.getvalue()).encode("utf-8")
    return _download(body, f"studyroom-mock-tests-{day}.csv", "text/csv; charset=utf-8")
