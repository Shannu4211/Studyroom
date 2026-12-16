"""Official past papers of the exam library, found by their link (update #24).

A mock test or a PYQ can remember which past paper it came from (`paper_url`). The link must be one
of the official papers listed in the library files, so a stored link is always an official one
and nobody can save a random web address through the API.
"""
from fastapi import HTTPException, status

from app.core.catalog import CatalogExam, PastPaper, get_catalog


def library_papers() -> dict[str, tuple[CatalogExam, PastPaper]]:
    """{paper link: (the library exam, the paper)} for every official paper in the library."""
    return {p.url: (exam, p) for exam in get_catalog().values() for p in exam.past_papers}


def paper_title(url: str | None) -> str | None:
    """The paper's title for showing, or None (no link, or the paper left the library later)."""
    found = library_papers().get(url) if url else None
    return found[1].title if found else None


def check_paper_url(url: str, exam_doc: dict | None = None) -> None:
    """422 unless `url` is an official library paper. If `exam_doc` (the user's exam) came from the
    library, the paper must belong to that same library exam (no CDS paper on an NDA exam)."""
    found = library_papers().get(url)
    if found is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "That isn't an official past paper from the exam library")
    source = (exam_doc or {}).get("catalog_id")
    if source and source != found[0].id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"That paper belongs to {found[0].short_name}, not to this exam"
        )


async def check_paper_for_exam(db, user: dict, exam_oid, url: str) -> None:
    """Same as check_paper_url, loading the user's own exam (`exam_oid`, or None for no exam)."""
    exam = await db.exams.find_one({"_id": exam_oid, "user_id": user["_id"]}, {"catalog_id": 1}) if exam_oid else None
    check_paper_url(url, exam)
