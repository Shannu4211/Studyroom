"""Update #2: daily study goal. Run with:  pytest -q"""
import itertools
from datetime import date, datetime, timedelta, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.core.study_stats import summarize
from app.main import app

TODAY = "2027-03-10"
_counter = itertools.count()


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


def add_session(fake_db, uid, day, minutes):
    ended = datetime(2027, 1, 1, tzinfo=timezone.utc) + timedelta(hours=next(_counter))
    fake_db._db["study_sessions"].insert_one(
        {"user_id": uid, "date": day, "minutes": minutes, "subject_id": None, "topic_id": None,
         "started_at": ended - timedelta(minutes=minutes), "ended_at": ended}
    )  # fmt: skip


def set_goal(client, auth, minutes):
    return client.patch("/api/auth/me", json={"daily_goal_minutes": minutes}, headers=auth)


def test_goal_is_off_by_default_and_can_be_set_and_cleared(client, auth):
    assert client.get("/api/auth/me", headers=auth).json()["daily_goal_minutes"] == 0
    r = set_goal(client, auth, 120)
    assert r.status_code == 200 and r.json()["daily_goal_minutes"] == 120
    assert client.get("/api/auth/me", headers=auth).json()["daily_goal_minutes"] == 120
    assert set_goal(client, auth, 0).json()["daily_goal_minutes"] == 0  # 0 = no goal
    # sending only a name keeps the goal
    set_goal(client, auth, 90)
    assert client.patch("/api/auth/me", json={"name": "Ravi K"}, headers=auth).json()["daily_goal_minutes"] == 90


@pytest.mark.parametrize("bad", [10, -5, 721, "two hours"])
def test_goal_limits(client, auth, bad):
    assert set_goal(client, auth, bad).status_code == 422


def test_with_a_goal_only_goal_days_count_for_the_streak():
    per_day = {"2027-03-08": 30, "2027-03-09": 130, "2027-03-10": 125}
    today = date(2027, 3, 10)
    assert summarize(per_day, today).streak.current == 3  # no goal: any study counts
    with_goal = summarize(per_day, today, goal_minutes=120)
    assert (with_goal.streak.current, with_goal.streak.longest) == (2, 2)  # the 8th missed the goal
    assert with_goal.goal_minutes == 120
    assert with_goal.today_minutes == 125  # the minutes themselves don't change


def test_dashboard_and_stats_use_the_users_goal(client, auth, fake_db):
    uid = ObjectId(client.get("/api/auth/me", headers=auth).json()["id"])
    add_session(fake_db, uid, "2027-03-09", 30)
    add_session(fake_db, uid, "2027-03-10", 60)
    set_goal(client, auth, 45)
    study = client.get("/api/dashboard", params={"today": TODAY}, headers=auth).json()["study"]
    stats = client.get("/api/stats", params={"today": TODAY}, headers=auth).json()
    assert study["goal_minutes"] == stats["goal_minutes"] == 45
    assert study["streak"] == stats["streak"] == {"current": 1, "longest": 1}  # only today reached 45 min


def test_goal_is_per_user(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    set_goal(client, a, 240)
    assert client.get("/api/auth/me", headers=b).json()["daily_goal_minutes"] == 0
