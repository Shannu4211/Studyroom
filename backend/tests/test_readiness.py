"""Update #21: readiness score per exam. Run with:  pytest -q"""
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.core.readiness import combine
from app.main import app

TODAY = "2027-03-10"


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, name="Ravi", email="ravi@test.com"):
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    return make_user(client)


def readiness(client, auth, today=TODAY):
    r = client.get("/api/readiness", params={"today": today}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def setup_exam(client, auth, name="UPSC"):
    exam = client.post("/api/exams", json={"name": name}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    return exam, subject


def topic(client, auth, subject_id, name, **changes):
    t = client.post(f"/api/subjects/{subject_id}/topics", json={"name": name}, headers=auth).json()
    if changes:
        t = client.patch(f"/api/topics/{t['id']}", json=changes, headers=auth).json()
    return t


def mock(client, auth, exam_id, scored, total=100, day=TODAY):
    body = {"name": "Mock", "date": day, "exam_id": exam_id, "total_marks": total, "scored_marks": scored,
            "attempted": 0, "correct": 0, "wrong": 0}
    assert client.post("/api/mock-tests", json=body, headers=auth).status_code == 201


# ---------- the formula ----------
def test_combine_uses_only_the_parts_with_data():
    assert combine({"syllabus": 60, "revision": 100, "mocks": 50}) == round((50 * 60 + 20 * 100 + 30 * 50) / 100)
    assert combine({"syllabus": 60, "revision": None, "mocks": None}) == 60  # only syllabus: it IS the score
    assert combine({"syllabus": 40, "revision": None, "mocks": 80}) == round((50 * 40 + 30 * 80) / 80)
    assert combine({"syllabus": None, "revision": None, "mocks": None}) is None


# ---------- the API ----------
def test_needs_login_and_a_valid_date(client, auth):
    assert client.get("/api/readiness", params={"today": TODAY}).status_code == 401
    assert client.get("/api/readiness", params={"today": "10-03-2027"}, headers=auth).status_code == 422


def test_an_exam_without_topics_has_no_score(client, auth):
    exam, _ = setup_exam(client, auth)
    [r] = readiness(client, auth)
    assert r["exam_id"] == exam["id"] and r["score"] is None


def test_new_exam_scores_zero_on_syllabus_and_says_what_is_missing(client, auth):
    _, s = setup_exam(client, auth)
    topic(client, auth, s["id"], "Preamble")
    [r] = readiness(client, auth)
    assert (r["score"], r["syllabus"], r["revision"], r["mocks"]) == (0, 0, None, None)
    assert r["missing"] == ["revision", "mocks"]


def test_syllabus_part_is_weighted_by_priority(client, auth):
    _, s = setup_exam(client, auth)
    topic(client, auth, s["id"], "Big", priority="high", status="done", today=TODAY)  # weight 3, done
    topic(client, auth, s["id"], "Normal")  # weight 2
    topic(client, auth, s["id"], "Small", priority="low")  # weight 1
    [r] = readiness(client, auth)
    assert r["syllabus"] == 50  # 3 of 6
    # Doing the Low topic instead would count far less:
    _, s2 = setup_exam(client, auth, "Other")
    topic(client, auth, s2["id"], "Big", priority="high")
    topic(client, auth, s2["id"], "Normal")
    topic(client, auth, s2["id"], "Small", priority="low", status="done", today=TODAY)
    assert readiness(client, auth)[1]["syllabus"] == 17  # 1 of 6


def test_revision_part_counts_overdue_topics(client, auth):
    _, s = setup_exam(client, auth)
    topic(client, auth, s["id"], "Overdue", status="done", today="2027-03-01")  # due 03-02: overdue
    topic(client, auth, s["id"], "Due today", status="done", today="2027-03-09")  # due 03-10: fine
    topic(client, auth, s["id"], "Fresh", status="done", today=TODAY)  # due tomorrow: fine
    topic(client, auth, s["id"], "Not done")
    [r] = readiness(client, auth)
    assert r["revision"] == 67  # 2 of 3 done topics are up to date
    assert r["syllabus"] == 75 and r["missing"] == ["mocks"]
    assert r["score"] == round((50 * 75 + 20 * 67) / 70)


def test_mock_part_uses_the_latest_five_tests_of_that_exam(client, auth):
    exam, s = setup_exam(client, auth)
    other, _ = setup_exam(client, auth, "Other")
    topic(client, auth, s["id"], "Preamble")
    mock(client, auth, exam["id"], 10, day="2027-01-01")  # the oldest: left out (only 5 are used)
    for scored in (40, 50, 60, 70, 80):
        mock(client, auth, exam["id"], scored)
    mock(client, auth, other["id"], 0)  # another exam's test doesn't count
    mock(client, auth, exam["id"], -20, day="2026-12-01")  # older still, and negative
    r = readiness(client, auth)[0]
    assert (r["mocks"], r["mock_tests"]) == (60, 5)
    assert r["score"] == round((50 * 0 + 30 * 60) / 80)


def test_negative_mock_scores_count_as_zero(client, auth):
    exam, s = setup_exam(client, auth)
    topic(client, auth, s["id"], "Preamble")
    mock(client, auth, exam["id"], -10)
    assert readiness(client, auth)[0]["mocks"] == 0


def test_dashboard_shows_readiness_on_each_exam(client, auth):
    _, s = setup_exam(client, auth)
    topic(client, auth, s["id"], "Preamble", status="done", today=TODAY)
    exams = client.get("/api/dashboard", params={"today": TODAY}, headers=auth).json()["exams"]
    assert exams[0]["readiness"]["syllabus"] == 100 and exams[0]["readiness"]["revision"] == 100


def test_users_only_see_their_own(client, auth, fake_db):
    exam, s = setup_exam(client, auth)
    topic(client, auth, s["id"], "Preamble", status="done", today=TODAY)
    other = make_user(client, "Sita", "sita@test.com")
    assert readiness(client, other) == []
    # Even a topic wrongly pointing at Ravi's exam from another user isn't counted.
    sita_id = ObjectId(client.get("/api/auth/me", headers=other).json()["id"])
    fake_db._db["topics"].insert_one(
        {"user_id": sita_id, "exam_id": ObjectId(exam["id"]), "subject_id": ObjectId(s["id"]), "name": "X", "status": "not_started"}
    )
    assert readiness(client, auth)[0]["syllabus"] == 100
