"""Dashboard tests. Run with:  pytest -q"""
import itertools
from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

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


def dashboard(client, auth, today=TODAY):
    r = client.get("/api/dashboard", params={"today": today}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def add_task(client, auth, title, day=TODAY, **extra):
    r = client.post("/api/tasks", json={"title": title, "date": day, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def add_exam(client, auth, name, exam_date=None):
    r = client.post("/api/exams", json={"name": name, "exam_date": exam_date}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def add_subject(client, auth, exam_id, name="Polity"):
    return client.post(f"/api/exams/{exam_id}/subjects", json={"name": name}, headers=auth).json()


def add_topic(client, auth, subject_id, name="Preamble"):
    return client.post(f"/api/subjects/{subject_id}/topics", json={"name": name}, headers=auth).json()


def finish(client, auth, topic_id, on_day):
    """Mark a topic done on `on_day`: its first revision is then due the next day."""
    r = client.patch(f"/api/topics/{topic_id}", json={"status": "done", "today": on_day}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- basics ----------
def test_dashboard_needs_login_and_a_valid_date(client, auth):
    assert client.get("/api/dashboard", params={"today": TODAY}).status_code == 401
    assert client.get("/api/dashboard", headers=auth).status_code == 422
    assert client.get("/api/dashboard", params={"today": "tomorrow"}, headers=auth).status_code == 422
    assert client.get("/api/dashboard", params={"today": "2027-02-30"}, headers=auth).status_code == 422


def test_empty_dashboard(client, auth):
    data = dashboard(client, auth)
    assert data["today"] == TODAY
    assert data["tasks"] == {"total": 0, "done": 0, "items": []}
    assert data["overdue_count"] == 0
    assert data["exams"] == []
    assert data["revision"] == {"count": 0, "items": []}
    study = data["study"]
    assert (study["today_minutes"], study["week_minutes"]) == (0, 0)
    assert study["streak"] == {"current": 0, "longest": 0}
    assert [d["date"] for d in study["daily"]] == [f"2027-03-{n:02d}" for n in range(4, 11)]
    assert all(d["minutes"] == 0 for d in study["daily"])


# ---------- tasks ----------
def test_todays_tasks_and_overdue_count(client, auth):
    a = add_task(client, auth, "A")
    add_task(client, auth, "B", priority="high")
    add_task(client, auth, "Tomorrow", day="2027-03-11")
    add_task(client, auth, "Old open", day="2027-03-05")
    old_done = add_task(client, auth, "Old done", day="2027-03-05")
    client.patch(f"/api/tasks/{a['id']}", json={"done": True}, headers=auth)
    client.patch(f"/api/tasks/{old_done['id']}", json={"done": True}, headers=auth)

    data = dashboard(client, auth)
    assert data["tasks"]["total"] == 2 and data["tasks"]["done"] == 1
    assert [t["title"] for t in data["tasks"]["items"]] == ["B", "A"]  # unfinished first
    assert data["overdue_count"] == 1  # only "Old open"

    # "today" is decided by the browser: a day later, the same tasks look different
    later = dashboard(client, auth, today="2027-03-11")
    assert [t["title"] for t in later["tasks"]["items"]] == ["Tomorrow"]
    assert later["overdue_count"] == 2  # B (unfinished, yesterday) + Old open


# ---------- exams: countdown and progress ----------
def test_exams_countdown_and_progress(client, auth):
    no_date = add_exam(client, auth, "No date")
    passed = add_exam(client, auth, "Passed", "2027-01-01")
    far = add_exam(client, auth, "Far", "2027-05-26")
    near = add_exam(client, auth, "Near", "2027-03-15")
    today_exam = add_exam(client, auth, "Today", TODAY)

    subject = add_subject(client, auth, near["id"])
    t1, t2 = add_topic(client, auth, subject["id"], "T1"), add_topic(client, auth, subject["id"], "T2")
    client.patch(f"/api/topics/{t1['id']}", json={"status": "done"}, headers=auth)
    assert t2["id"]

    exams = dashboard(client, auth)["exams"]
    # Upcoming exams first (nearest first), then the rest by name
    assert [e["name"] for e in exams] == ["Today", "Near", "Far", "No date", "Passed"]
    by_name = {e["name"]: e for e in exams}
    assert by_name["Today"]["days_left"] == 0
    assert by_name["Near"]["days_left"] == 5
    assert by_name["Far"]["days_left"] == 77
    assert by_name["Passed"]["days_left"] < 0
    assert by_name["No date"]["days_left"] is None
    assert by_name["Near"]["progress"] == {"total": 2, "done": 1, "percent": 50}
    assert by_name["Far"]["progress"] == {"total": 0, "done": 0, "percent": 0}
    assert {no_date["id"], passed["id"], far["id"], today_exam["id"]} <= {e["id"] for e in exams}


# ---------- revision due ----------
def test_revision_due_is_worked_out_at_query_time(client, auth, fake_db):
    exam = add_exam(client, auth, "UPSC")
    subject = add_subject(client, auth, exam["id"], "Polity")
    overdue = add_topic(client, auth, subject["id"], "Overdue topic")
    due_today = add_topic(client, auth, subject["id"], "Due today")
    tomorrow = add_topic(client, auth, subject["id"], "Due tomorrow")
    add_topic(client, auth, subject["id"], "Never done")  # next_revision_at stays null

    finish(client, auth, overdue["id"], "2027-03-08")  # due on the 9th: overdue on the 10th
    finish(client, auth, due_today["id"], "2027-03-09")  # due on the 10th
    finish(client, auth, tomorrow["id"], "2027-03-10")  # due on the 11th

    rev = dashboard(client, auth)["revision"]
    assert rev["count"] == 2
    assert [i["topic_name"] for i in rev["items"]] == ["Overdue topic", "Due today"]  # oldest due first
    first = rev["items"][0]
    assert first["subject_name"] == "Polity" and first["subject_id"] == subject["id"]
    assert first["exam_name"] == "UPSC" and first["exam_id"] == exam["id"]
    assert first["due_date"] == "2027-03-09" and first["days"] == -1
    assert first["revision_number"] == 1 and first["total_revisions"] == 4
    assert rev["items"][1]["days"] == 0

    # The next day, the third topic is due as well. Nothing was stored or changed.
    assert dashboard(client, auth, today="2027-03-11")["revision"]["count"] == 3


def test_revision_list_is_limited_but_count_is_complete(client, auth, fake_db):
    exam = add_exam(client, auth, "UPSC")
    subject = add_subject(client, auth, exam["id"])
    for i in range(7):
        topic = add_topic(client, auth, subject["id"], f"T{i}")
        finish(client, auth, topic["id"], f"2027-03-0{1 + i}")  # due on the 2nd, 3rd, ... 8th
    rev = dashboard(client, auth)["revision"]
    assert rev["count"] == 7 and len(rev["items"]) == 5
    assert [i["topic_name"] for i in rev["items"]] == ["T0", "T1", "T2", "T3", "T4"]


# ---------- user A can't see user B's data ----------
def test_users_only_see_their_own_dashboard(client, fake_db):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")

    exam = add_exam(client, a, "Alice exam", "2027-03-20")
    subject = add_subject(client, a, exam["id"])
    topic = add_topic(client, a, subject["id"])
    finish(client, a, topic["id"], "2027-03-08")  # revision due on the 9th
    add_task(client, a, "Alice today", TODAY)
    add_task(client, a, "Alice old", "2027-03-01")

    bob = dashboard(client, b)
    assert bob["tasks"] == {"total": 0, "done": 0, "items": []}
    assert bob["overdue_count"] == 0
    assert bob["exams"] == []
    assert bob["revision"] == {"count": 0, "items": []}

    alice = dashboard(client, a)
    assert alice["tasks"]["total"] == 1 and alice["overdue_count"] == 1
    assert alice["revision"]["count"] == 1 and [e["name"] for e in alice["exams"]] == ["Alice exam"]


# ---------- study time (update #1) ----------
_session_counter = itertools.count()


def user_id(client, auth):
    return ObjectId(client.get("/api/auth/me", headers=auth).json()["id"])


def add_session(fake_db, uid, day, minutes, ended_at=None):
    """Put a focus session straight into the database (the API refuses dates in the future)."""
    n = next(_session_counter)
    ended = ended_at or datetime(2027, 1, 1, tzinfo=timezone.utc) + timedelta(hours=n)
    fake_db._db["study_sessions"].insert_one(
        {
            "user_id": uid,
            "date": day,
            "minutes": minutes,
            "subject_id": None,
            "topic_id": None,
            "started_at": ended - timedelta(minutes=minutes),
            "ended_at": ended,
        }
    )


def test_study_time_today_week_and_streak(client, auth, fake_db):
    uid = user_id(client, auth)
    add_session(fake_db, uid, "2027-03-10", 25)
    add_session(fake_db, uid, "2027-03-10", 50)  # sessions on the same day add up
    add_session(fake_db, uid, "2027-03-09", 40)
    add_session(fake_db, uid, "2027-03-08", 10)  # Monday: first day of this week
    add_session(fake_db, uid, "2027-03-07", 100)  # Sunday: last week, but still part of the streak

    study = dashboard(client, auth)["study"]
    assert study["today_minutes"] == 75
    assert study["week_minutes"] == 75 + 40 + 10
    assert study["streak"] == {"current": 4, "longest": 4}
    assert {d["date"]: d["minutes"] for d in study["daily"]}["2027-03-07"] == 100
    assert study["daily"][-1] == {"date": "2027-03-10", "minutes": 75}  # today is last


def test_study_time_uses_the_users_own_day(client, auth, fake_db):
    # A session that ended at 00:30 UTC on the 11th (6:00 am IST) but that the browser saved as the
    # 10th still counts for the 10th: the day comes from the user's side, not from the server's clock.
    uid = user_id(client, auth)
    add_session(fake_db, uid, "2027-03-10", 30, ended_at=datetime(2027, 3, 11, 0, 30, tzinfo=timezone.utc))
    assert dashboard(client, auth)["study"]["today_minutes"] == 30
    assert dashboard(client, auth, today="2027-03-11")["study"]["today_minutes"] == 0


def test_study_time_matches_the_stats_tab(client, auth, fake_db):
    uid = user_id(client, auth)
    for day, minutes in [("2027-03-10", 25), ("2027-03-09", 60), ("2027-03-05", 15), ("2027-02-20", 45)]:
        add_session(fake_db, uid, day, minutes)
    study = dashboard(client, auth)["study"]
    stats = client.get("/api/stats", params={"today": TODAY}, headers=auth).json()
    for key in ("today_minutes", "week_minutes", "streak", "daily"):
        assert study[key] == stats[key], key


def test_users_only_see_their_own_study_time(client, fake_db):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    add_session(fake_db, user_id(client, a), TODAY, 90)
    assert dashboard(client, b)["study"]["today_minutes"] == 0
    assert dashboard(client, b)["study"]["streak"] == {"current": 0, "longest": 0}
    assert dashboard(client, a)["study"]["today_minutes"] == 90
