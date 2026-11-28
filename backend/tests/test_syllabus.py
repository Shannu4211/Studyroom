"""Syllabus tests: exams -> subjects -> topics. Run with:  pytest -q"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import syllabus

FAKE_ID = "64b000000000000000000000"  # a valid ObjectId that doesn't exist


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, name="Ravi", email="ravi@test.com"):
    """Register + log in. Returns the Authorization header."""
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    return make_user(client)


def add_exam(client, auth, name="UPSC CSE", **extra):
    r = client.post("/api/exams", json={"name": name, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def add_subject(client, auth, exam_id, name="Polity"):
    r = client.post(f"/api/exams/{exam_id}/subjects", json={"name": name}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def add_topic(client, auth, subject_id, name="Preamble"):
    r = client.post(f"/api/subjects/{subject_id}/topics", json={"name": name}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.get("/api/exams").status_code == 401
    assert client.post("/api/exams", json={"name": "x"}).status_code == 401
    assert client.get(f"/api/exams/{FAKE_ID}/subjects").status_code == 401
    assert client.get(f"/api/subjects/{FAKE_ID}/topics").status_code == 401
    assert client.patch(f"/api/topics/{FAKE_ID}", json={"status": "done"}).status_code == 401


# ---------- exams ----------
def test_exam_crud(client, auth):
    exam = add_exam(client, auth, "UPSC CSE", exam_date="2027-05-26")
    assert exam["name"] == "UPSC CSE"
    assert exam["exam_date"] == "2027-05-26"
    assert exam["progress"] == {"total": 0, "done": 0, "percent": 0}

    assert [e["id"] for e in client.get("/api/exams", headers=auth).json()] == [exam["id"]]

    r = client.patch(f"/api/exams/{exam['id']}", json={"name": "UPSC 2027"}, headers=auth)
    assert r.status_code == 200 and r.json()["name"] == "UPSC 2027"
    assert r.json()["exam_date"] == "2027-05-26"  # untouched

    # sending null clears the date
    r = client.patch(f"/api/exams/{exam['id']}", json={"exam_date": None}, headers=auth)
    assert r.json()["exam_date"] is None

    assert client.delete(f"/api/exams/{exam['id']}", headers=auth).status_code == 204
    assert client.get("/api/exams", headers=auth).json() == []


def test_exam_validation(client, auth):
    assert client.post("/api/exams", json={"name": "   "}, headers=auth).status_code == 422
    assert client.post("/api/exams", json={"name": "x" * 201}, headers=auth).status_code == 422
    assert client.post("/api/exams", json={"name": "A", "exam_date": "26-05-2027"}, headers=auth).status_code == 422
    assert client.post("/api/exams", json={"name": "A", "exam_date": "2027-13-40"}, headers=auth).status_code == 422
    # name is trimmed
    assert add_exam(client, auth, "  SSC  ")["name"] == "SSC"


def test_exam_limit(client, auth, monkeypatch):
    monkeypatch.setattr(syllabus, "MAX_EXAMS_PER_USER", 2)
    add_exam(client, auth, "A")
    add_exam(client, auth, "B")
    r = client.post("/api/exams", json={"name": "C"}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- subjects ----------
def test_subject_crud_and_order(client, auth):
    exam = add_exam(client, auth)
    s1 = add_subject(client, auth, exam["id"], "Polity")
    s2 = add_subject(client, auth, exam["id"], "History")
    assert s2["order"] == s1["order"] + 1

    names = [s["name"] for s in client.get(f"/api/exams/{exam['id']}/subjects", headers=auth).json()]
    assert names == ["Polity", "History"]

    r = client.patch(f"/api/subjects/{s1['id']}", json={"name": "Indian Polity"}, headers=auth)
    assert r.status_code == 200 and r.json()["name"] == "Indian Polity"

    assert client.delete(f"/api/subjects/{s1['id']}", headers=auth).status_code == 204
    names = [s["name"] for s in client.get(f"/api/exams/{exam['id']}/subjects", headers=auth).json()]
    assert names == ["History"]


def test_subject_limit(client, auth, monkeypatch):
    monkeypatch.setattr(syllabus, "MAX_SUBJECTS_PER_EXAM", 1)
    exam = add_exam(client, auth)
    add_subject(client, auth, exam["id"], "A")
    r = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "B"}, headers=auth)
    assert r.status_code == 400


# ---------- topics ----------
def test_topic_crud_and_status(client, auth):
    exam = add_exam(client, auth)
    subject = add_subject(client, auth, exam["id"])
    topic = add_topic(client, auth, subject["id"], "Preamble")
    assert topic["status"] == "not_started"
    assert topic["last_studied_at"] is None
    assert topic["notes_count"] == 0
    assert topic["exam_id"] == exam["id"]

    r = client.patch(f"/api/topics/{topic['id']}", json={"status": "in_progress"}, headers=auth)
    assert r.status_code == 200
    assert r.json()["status"] == "in_progress"
    assert r.json()["last_studied_at"] is not None

    r = client.patch(f"/api/topics/{topic['id']}", json={"name": "The Preamble"}, headers=auth)
    assert r.json()["name"] == "The Preamble" and r.json()["status"] == "in_progress"

    # a status that doesn't exist is rejected
    assert client.patch(f"/api/topics/{topic['id']}", json={"status": "finished"}, headers=auth).status_code == 422

    # moving back to not_started keeps the old last_studied_at
    r = client.patch(f"/api/topics/{topic['id']}", json={"status": "not_started"}, headers=auth)
    assert r.json()["status"] == "not_started" and r.json()["last_studied_at"] is not None

    assert client.delete(f"/api/topics/{topic['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json() == []


def test_topic_limit(client, auth, monkeypatch):
    monkeypatch.setattr(syllabus, "MAX_TOPICS_PER_SUBJECT", 1)
    exam = add_exam(client, auth)
    subject = add_subject(client, auth, exam["id"])
    add_topic(client, auth, subject["id"], "A")
    r = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "B"}, headers=auth)
    assert r.status_code == 400


# ---------- progress ----------
def test_progress_per_subject_and_exam(client, auth):
    exam = add_exam(client, auth)
    polity = add_subject(client, auth, exam["id"], "Polity")
    history = add_subject(client, auth, exam["id"], "History")
    empty = add_subject(client, auth, exam["id"], "Empty")

    t1 = add_topic(client, auth, polity["id"], "T1")
    t2 = add_topic(client, auth, polity["id"], "T2")
    add_topic(client, auth, polity["id"], "T3")
    t4 = add_topic(client, auth, history["id"], "T4")

    client.patch(f"/api/topics/{t1['id']}", json={"status": "done"}, headers=auth)
    client.patch(f"/api/topics/{t2['id']}", json={"status": "in_progress"}, headers=auth)  # not counted
    client.patch(f"/api/topics/{t4['id']}", json={"status": "done"}, headers=auth)

    subjects = {s["name"]: s["progress"] for s in client.get(f"/api/exams/{exam['id']}/subjects", headers=auth).json()}
    assert subjects["Polity"] == {"total": 3, "done": 1, "percent": 33}
    assert subjects["History"] == {"total": 1, "done": 1, "percent": 100}
    assert subjects["Empty"] == {"total": 0, "done": 0, "percent": 0}

    exam_out = client.get("/api/exams", headers=auth).json()[0]
    assert exam_out["progress"] == {"total": 4, "done": 2, "percent": 50}
    assert empty["progress"]["percent"] == 0


def test_progress_is_per_exam(client, auth):
    e1, e2 = add_exam(client, auth, "E1"), add_exam(client, auth, "E2")
    t = add_topic(client, auth, add_subject(client, auth, e1["id"])["id"])
    add_topic(client, auth, add_subject(client, auth, e2["id"])["id"])
    client.patch(f"/api/topics/{t['id']}", json={"status": "done"}, headers=auth)

    by_name = {e["name"]: e["progress"] for e in client.get("/api/exams", headers=auth).json()}
    assert by_name["E1"]["percent"] == 100
    assert by_name["E2"]["percent"] == 0


# ---------- cascade delete ----------
def test_delete_subject_removes_its_topics(client, auth, fake_db):
    exam = add_exam(client, auth)
    s1 = add_subject(client, auth, exam["id"], "S1")
    s2 = add_subject(client, auth, exam["id"], "S2")
    add_topic(client, auth, s1["id"])
    add_topic(client, auth, s2["id"])

    client.delete(f"/api/subjects/{s1['id']}", headers=auth)
    assert fake_db._db["topics"].count_documents({}) == 1  # only S2's topic is left


def test_delete_exam_removes_everything_inside(client, auth, fake_db):
    keep = add_exam(client, auth, "Keep")
    drop = add_exam(client, auth, "Drop")
    keep_topic = add_topic(client, auth, add_subject(client, auth, keep["id"])["id"])
    for s in ("S1", "S2"):
        add_topic(client, auth, add_subject(client, auth, drop["id"], s)["id"])

    client.delete(f"/api/exams/{drop['id']}", headers=auth)

    assert fake_db._db["exams"].count_documents({}) == 1
    assert fake_db._db["subjects"].count_documents({}) == 1
    topics = list(fake_db._db["topics"].find({}))
    assert len(topics) == 1 and str(topics[0]["_id"]) == keep_topic["id"]


# ---------- bad ids -> 404 ----------
@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_ids_return_404(client, auth, bad_id):
    assert client.patch(f"/api/exams/{bad_id}", json={"name": "x"}, headers=auth).status_code == 404
    assert client.delete(f"/api/exams/{bad_id}", headers=auth).status_code == 404
    assert client.get(f"/api/exams/{bad_id}/subjects", headers=auth).status_code == 404
    assert client.post(f"/api/exams/{bad_id}/subjects", json={"name": "x"}, headers=auth).status_code == 404
    assert client.patch(f"/api/subjects/{bad_id}", json={"name": "x"}, headers=auth).status_code == 404
    assert client.delete(f"/api/subjects/{bad_id}", headers=auth).status_code == 404
    assert client.get(f"/api/subjects/{bad_id}/topics", headers=auth).status_code == 404
    assert client.post(f"/api/subjects/{bad_id}/topics", json={"name": "x"}, headers=auth).status_code == 404
    assert client.patch(f"/api/topics/{bad_id}", json={"status": "done"}, headers=auth).status_code == 404
    assert client.delete(f"/api/topics/{bad_id}", headers=auth).status_code == 404


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_data(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")

    exam = add_exam(client, a, "Alice exam")
    subject = add_subject(client, a, exam["id"], "Alice subject")
    topic = add_topic(client, a, subject["id"], "Alice topic")

    # Bob's lists are empty
    assert client.get("/api/exams", headers=b).json() == []

    # Bob gets 404 (not 403, so he can't even tell the id exists) on everything of Alice's
    assert client.get(f"/api/exams/{exam['id']}/subjects", headers=b).status_code == 404
    assert client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "hack"}, headers=b).status_code == 404
    assert client.patch(f"/api/exams/{exam['id']}", json={"name": "hacked"}, headers=b).status_code == 404
    assert client.delete(f"/api/exams/{exam['id']}", headers=b).status_code == 404
    assert client.patch(f"/api/subjects/{subject['id']}", json={"name": "hacked"}, headers=b).status_code == 404
    assert client.delete(f"/api/subjects/{subject['id']}", headers=b).status_code == 404
    assert client.get(f"/api/subjects/{subject['id']}/topics", headers=b).status_code == 404
    assert client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "hack"}, headers=b).status_code == 404
    assert client.patch(f"/api/topics/{topic['id']}", json={"status": "done"}, headers=b).status_code == 404
    assert client.delete(f"/api/topics/{topic['id']}", headers=b).status_code == 404

    # Bob's progress isn't affected by Alice's data, and Alice's data is unchanged
    exams = client.get("/api/exams", headers=a).json()
    assert [e["name"] for e in exams] == ["Alice exam"]
    topics = client.get(f"/api/subjects/{subject['id']}/topics", headers=a).json()
    assert [t["status"] for t in topics] == ["not_started"]
