from pydantic import BaseModel


class Readiness(BaseModel):
    """How ready you are for one exam (update #21). Every part is 0-100, or None = no data yet.

    score = a weighted average of the parts that have data (see core/readiness.py for the weights).
    A missing part is left out (it never counts as 0), and listed in `missing` so the app can say why.
    """

    exam_id: str
    score: int | None = None  # None = nothing to measure yet (no topics)
    syllabus: int | None = None  # topics done, weighted by priority (High counts most)
    revision: int | None = None  # done topics whose revision isn't overdue
    mocks: int | None = None  # average score of your latest mock tests for this exam
    mock_tests: int = 0  # how many mock tests the `mocks` part is based on
    missing: list[str] = []  # parts left out for lack of data: "revision", "mocks"
