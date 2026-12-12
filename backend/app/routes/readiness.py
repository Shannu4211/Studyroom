"""Readiness score of each of your exams (update #21). See core/readiness.py for how it's worked out."""
from fastapi import APIRouter, Depends, Query

from app.core.database import get_db
from app.core.readiness import readiness_by_exam
from app.core.security import get_current_user
from app.core.timeutil import valid_date
from app.routes.syllabus import MAX_EXAMS_PER_USER
from app.schemas.readiness import Readiness

router = APIRouter(prefix="/api/readiness", tags=["readiness"])


@router.get("", response_model=list[Readiness])
async def get_readiness(
    today: str = Query(description="Today in the user's time zone, YYYY-MM-DD (for overdue revisions)"),
    user: dict = Depends(get_current_user),
):
    """Every exam of yours, oldest first (the same order as GET /api/exams)."""
    today = valid_date(today, "today")
    db = get_db()
    exams = await db.exams.find({"user_id": user["_id"]}, {"_id": 1}).sort("created_at", 1).to_list(MAX_EXAMS_PER_USER)
    return await readiness_by_exam(db, user, today, [e["_id"] for e in exams])
