"""Study stats tests. Run with:  pytest -q"""
import itertools
from datetime import date, datetime, timedelta, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.main import app
from app.routes.stats import calculate_streak

TODAY = "2027-03-10"  # a Wednesday, so this week is Mon 8 March to Sun 14 March
_counter = itertools.count()  # makes every fake session's start/end unique (there is a unique index)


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


def user_id(client, auth):
    return ObjectId(client.get("/api/auth/me", headers=auth).json()["id"])


def add_session(fake_db, uid, day, minutes, subject_id=None):
    """Put a session straight into the database, on any day (the API refuses dates in the future)."""
    n = next(_counter)
    started = datetime(2027, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=n * 10)
    fake_db._db["study_sessions"].insert_one(
        {
            "user_id": uid,
            "date": day,
            "minutes": minutes,
            "subject_id": ObjectId(subject_id) if subject_id else None,
            "topic_id": None,
            "started_at": started,
            "ended_at": started + timedelta(minutes=minutes),
        }
    )


def stats(client, auth, today=TODAY, **params):
    r = client.get("/api/stats", params={"today": today, **params}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def add_subject(client, auth, name):
    exam = client.post("/api/exams", json={"name": f"Exam for {name}"}, headers=auth).json()
    return client.post(f"/api/exams/{exam['id']}/subjects", json={"name": name}, headers=auth).json()


def d(text):
    return date.fromisoformat(text)


# ---------- the streak rule, as a plain function ----------
def test_streak_when_today_is_studied():
    s = calculate_streak({d("2027-03-08"), d("2027-03-09"), d("2027-03-10")}, d(TODAY))
    assert (s.current, s.longest) == (3, 3)


def test_streak_is_not_lost_until_the_day_ends():
    # Nothing studied yet today, but yesterday and the day before count: the streak is still alive.
    s = calculate_streak({d("2027-03-08"), d("2027-03-09")}, d(TODAY))
    assert (s.current, s.longest) == (2, 2)


def test_streak_is_lost_after_a_missed_day():
    s = calculate_streak({d("2027-03-07"), d("2027-03-08")}, d(TODAY))  # nothing on the 9th or the 10th
    assert (s.current, s.longest) == (0, 2)


def test_longest_streak_can_be_older_than_the_current_one():
    days = {d(f"2027-02-{n:02d}") for n in range(1, 6)} | {d("2027-02-20"), d("2027-03-10")}
    s = calculate_streak(days, d(TODAY))
    assert (s.current, s.longest) == (1, 5)


def test_streak_with_no_days_and_across_month_and_year_ends():
    assert calculate_streak(set(), d(TODAY)).model_dump() == {"current": 0, "longest": 0}
    s = calculate_streak({d("2026-12-30"), d("2026-12-31"), d("2027-01-01")}, d("2027-01-01"))
    assert (s.current, s.longest) == (3, 3)


# ---------- the endpoint ----------
def test_stats_need_login_and_valid_input(client, auth):
    assert client.get("/api/stats", params={"today": TODAY}).status_code == 401
    assert client.get("/api/stats", headers=auth).status_code == 422
    assert client.get("/api/stats", params={"today": "tomorrow"}, headers=auth).status_code == 422
    assert client.get("/api/stats", params={"today": TODAY, "range": "year"}, headers=auth).status_code == 422


def test_empty_stats(client, auth):
    data = stats(client, auth)
    assert data["today"] == TODAY and data["week_start"] == "2027-03-08"
    assert (data["today_minutes"], data["week_minutes"], data["total_minutes"]) == (0, 0, 0)
    assert data["streak"] == {"current": 0, "longest": 0}
    assert [x["date"] for x in data["daily"]] == [f"2027-03-{n:02d}" for n in range(4, 11)]
    assert all(x["minutes"] == 0 for x in data["daily"])
    assert data["range"] == "week" and data["by_subject"] == []


def test_today_week_and_total_minutes(client, auth, fake_db):
    uid = user_id(client, auth)
    add_session(fake_db, uid, "2027-03-10", 25)
    add_session(fake_db, uid, "2027-03-10", 30)  # two sessions on the same day add up
    add_session(fake_db, uid, "2027-03-09", 40)
    add_session(fake_db, uid, "2027-03-08", 10)  # Monday: first day of this week
    add_session(fake_db, uid, "2027-03-07", 100)  # Sunday: last week
    add_session(fake_db, uid, "2027-03-15", 5)  # next Monday: next week

    data = stats(client, auth)
    assert data["today_minutes"] == 55
    assert data["week_minutes"] == 55 + 40 + 10
    assert data["total_minutes"] == 55 + 40 + 10 + 100 + 5
    by_day = {x["date"]: x["minutes"] for x in data["daily"]}
    assert by_day == {
        "2027-03-04": 0, "2027-03-05": 0, "2027-03-06": 0,
        "2027-03-07": 100, "2027-03-08": 10, "2027-03-09": 40, "2027-03-10": 55,
    }  # fmt: skip
    assert data["streak"] == {"current": 4, "longest": 4}  # 7th, 8th, 9th, 10th (the 15th is not connected)


def test_today_is_decided_by_the_browser(client, auth, fake_db):
    uid = user_id(client, auth)
    add_session(fake_db, uid, "2027-03-10", 25)
    # The same data, seen from the next day: nothing "today" yet, but the streak is still alive.
    data = stats(client, auth, today="2027-03-11")
    assert data["today_minutes"] == 0 and data["week_minutes"] == 25
    assert data["streak"]["current"] == 1
    # Two days later the streak is gone.
    assert stats(client, auth, today="2027-03-12")["streak"] == {"current": 0, "longest": 1}


def test_week_starts_on_monday_even_on_a_sunday(client, auth, fake_db):
    uid = user_id(client, auth)
    add_session(fake_db, uid, "2027-03-08", 20)  # Monday
    add_session(fake_db, uid, "2027-03-14", 30)  # Sunday
    data = stats(client, auth, today="2027-03-14")
    assert data["week_start"] == "2027-03-08" and data["week_minutes"] == 50


# ---------- hours per subject ----------
def test_minutes_per_subject_for_each_range(client, auth, fake_db):
    uid = user_id(client, auth)
    polity, history = add_subject(client, auth, "Polity"), add_subject(client, auth, "History")
    add_session(fake_db, uid, "2027-03-10", 30, polity["id"])  # this week
    add_session(fake_db, uid, "2027-03-09", 20, history["id"])  # this week
    add_session(fake_db, uid, "2027-03-08", 10)  # this week, no subject
    add_session(fake_db, uid, "2027-02-17", 60, polity["id"])  # 21 days ago: inside the last 30 days
    add_session(fake_db, uid, "2027-01-20", 15, history["id"])  # 49 days ago: only in "all"

    def rows(range_):
        return [(r["subject_name"], r["minutes"]) for r in stats(client, auth, range=range_)["by_subject"]]

    assert rows("week") == [("Polity", 30), ("History", 20), ("No subject", 10)]  # most minutes first
    assert rows("30d") == [("Polity", 90), ("History", 20), ("No subject", 10)]
    assert rows("all") == [("Polity", 90), ("History", 35), ("No subject", 10)]
    assert stats(client, auth)["range"] == "week"  # the default
    assert stats(client, auth, range="all")["by_subject"][0]["subject_id"] == polity["id"]
    assert stats(client, auth, range="all")["by_subject"][-1]["subject_id"] is None


def test_30_day_range_includes_today_and_the_day_30_days_back(client, auth, fake_db):
    uid = user_id(client, auth)
    add_session(fake_db, uid, "2027-02-09", 7)  # 29 days before today: the first day of the range
    add_session(fake_db, uid, "2027-02-08", 9)  # 30 days before today: just outside
    assert [r["minutes"] for r in stats(client, auth, range="30d")["by_subject"]] == [7]


def test_time_of_a_deleted_subject_moves_to_no_subject(client, auth, fake_db):
    uid = user_id(client, auth)
    polity = add_subject(client, auth, "Polity")
    add_session(fake_db, uid, "2027-03-10", 30, polity["id"])
    add_session(fake_db, uid, "2027-03-10", 5)  # was never linked

    client.delete(f"/api/subjects/{polity['id']}", headers=auth)  # the API unlinks the sessions
    rows = stats(client, auth)["by_subject"]
    assert [(r["subject_name"], r["minutes"], r["subject_id"]) for r in rows] == [("No subject", 35, None)]
    assert stats(client, auth)["today_minutes"] == 35  # the study time itself is not lost


def test_a_subject_that_vanished_without_unlinking_is_still_shown_safely(client, auth, fake_db):
    uid = user_id(client, auth)
    polity = add_subject(client, auth, "Polity")
    add_session(fake_db, uid, "2027-03-10", 30, polity["id"])
    add_session(fake_db, uid, "2027-03-10", 5)
    fake_db._db["subjects"].delete_many({})  # simulate a dangling subject_id
    rows = stats(client, auth)["by_subject"]
    assert [(r["subject_name"], r["minutes"]) for r in rows] == [("No subject", 35)]


# ---------- user A can't see user B's data ----------
def test_users_only_see_their_own_stats(client, fake_db):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    polity = add_subject(client, a, "Polity")
    add_session(fake_db, user_id(client, a), "2027-03-10", 90, polity["id"])
    add_session(fake_db, user_id(client, a), "2027-03-09", 30)

    bob = stats(client, b, range="all")
    assert (bob["today_minutes"], bob["week_minutes"], bob["total_minutes"]) == (0, 0, 0)
    assert bob["streak"] == {"current": 0, "longest": 0} and bob["by_subject"] == []

    alice = stats(client, a, range="all")
    assert alice["total_minutes"] == 120 and alice["streak"]["current"] == 2
    assert [(r["subject_name"], r["minutes"]) for r in alice["by_subject"]] == [("Polity", 90), ("No subject", 30)]
