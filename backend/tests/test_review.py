"""Update #12: weekly review. Run with:  pytest -q"""
import itertools
from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.main import app

TODAY = "2027-03-10"  # a Wednesday: the week is Mon 8 to Sun 14 March
_n = itertools.count()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, name="Ravi", email="ravi@test.com"):
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def review(client, auth, **params):
    r = client.get("/api/review/week", params={"today": TODAY, **params}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def add_session(fake_db, uid, day, minutes):
    ended = datetime(2027, 1, 1, tzinfo=timezone.utc) + timedelta(hours=next(_n))
    fake_db._db["study_sessions"].insert_one(
        {"user_id": uid, "date": day, "minutes": minutes, "subject_id": None, "topic_id": None,
         "started_at": ended - timedelta(minutes=minutes), "ended_at": ended}
    )  # fmt: skip


def test_empty_week(client):
    auth = make_user(client)
    data = review(client, auth)
    assert (data["week_start"], data["week_end"]) == ("2027-03-08", "2027-03-14")
    assert data["study_minutes"] == 0 and len(data["daily"]) == 7
    assert data["mock_average_percent"] is None and data["tasks_total"] == 0


def test_week_numbers(client, fake_db):
    auth = make_user(client)
    uid = ObjectId(client.get("/api/auth/me", headers=auth).json()["id"])
    client.patch("/api/auth/me", json={"daily_goal_minutes": 60}, headers=auth)
    add_session(fake_db, uid, "2027-03-08", 90)
    add_session(fake_db, uid, "2027-03-09", 30)
    add_session(fake_db, uid, "2027-03-03", 45)  # last week
    t = client.post("/api/tasks", json={"title": "A", "date": "2027-03-09"}, headers=auth).json()
    client.post("/api/tasks", json={"title": "B", "date": "2027-03-12"}, headers=auth)
    client.post("/api/tasks", json={"title": "Next week", "date": "2027-03-15"}, headers=auth)
    client.patch(f"/api/tasks/{t['id']}", json={"done": True}, headers=auth)
    for day, scored in (("2027-03-09", 120), ("2027-03-10", 140), ("2027-03-02", 100)):
        client.post("/api/mock-tests", json={"name": "T", "date": day, "total_marks": 200, "scored_marks": scored, "attempted": 10, "correct": 5, "wrong": 5}, headers=auth)
    client.post("/api/current-affairs", json={"title": "News", "date": "2027-03-11", "category": "economy"}, headers=auth)

    data = review(client, auth)
    assert data["study_minutes"] == 120 and data["study_minutes_previous_week"] == 45
    assert data["days_studied"] == 2 and data["days_goal_met"] == 1 and data["goal_minutes"] == 60
    assert (data["tasks_total"], data["tasks_done"]) == (2, 1)
    assert data["mock_tests"] == 2 and data["mock_average_percent"] == 65.0 and data["mock_average_previous_week"] == 50.0
    assert data["current_affairs_added"] == 1

    last_week = review(client, auth, date="2027-03-03")
    assert last_week["week_start"] == "2027-03-01" and last_week["study_minutes"] == 45


def test_revisions_overdue_and_due(client):
    auth = make_user(client)
    exam = client.post("/api/exams", json={"name": "E"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "S"}, headers=auth).json()
    for name, finished in (("late", "2027-03-05"), ("this week", "2027-03-11")):
        topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": name}, headers=auth).json()
        client.patch(f"/api/topics/{topic['id']}", json={"status": "done", "today": finished}, headers=auth)
    data = review(client, auth)
    assert data["revisions_overdue"] == 1  # due on the 6th
    assert data["revisions_due_this_week"] == 1  # due on the 12th


def test_validation_and_isolation(client, fake_db):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    assert client.get("/api/review/week", headers=a).status_code == 422
    assert client.get("/api/review/week", params={"today": TODAY, "date": "x"}, headers=a).status_code == 422
    add_session(fake_db, ObjectId(client.get("/api/auth/me", headers=a).json()["id"]), "2027-03-09", 50)
    assert review(client, b)["study_minutes"] == 0
    assert review(client, a)["study_minutes"] == 50
