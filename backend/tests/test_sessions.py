"""Study session tests. Run with:  pytest -q"""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import sessions as sessions_routes

FAKE_ID = "64b000000000000000000000"  # a valid ObjectId that doesn't exist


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


def iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


def payload(minutes=25, ago=10, wall=None, **extra):
    """A session that ended `ago` minutes ago. `wall` = minutes between start and end (default: same as minutes)."""
    ended = (datetime.now(timezone.utc) - timedelta(minutes=ago)).replace(microsecond=0)
    started = ended - timedelta(minutes=wall or minutes)
    return {
        "minutes": minutes,
        "started_at": iso(started),
        "ended_at": iso(ended),
        "date": ended.date().isoformat(),
        **extra,
    }


def save(client, auth, **kwargs):
    r = client.post("/api/sessions", json=payload(**kwargs), headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def add_syllabus(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth).json()
    return exam, subject, topic


def topic_last_studied(client, auth, subject_id):
    topic = client.get(f"/api/subjects/{subject_id}/topics", headers=auth).json()[0]
    return datetime.fromisoformat(topic["last_studied_at"]) if topic["last_studied_at"] else None


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.post("/api/sessions", json=payload()).status_code == 401
    assert client.get("/api/sessions").status_code == 401
    assert client.delete(f"/api/sessions/{FAKE_ID}").status_code == 401


# ---------- create, duplicates ----------
def test_create_session(client, auth):
    body = payload(minutes=25)
    r = client.post("/api/sessions", json=body, headers=auth)
    assert r.status_code == 201
    s = r.json()
    assert s["minutes"] == 25 and s["date"] == body["date"]
    assert s["topic_id"] is None and s["subject_id"] is None
    assert s["started_at"].endswith("Z") or "+00:00" in s["started_at"]  # sent as UTC


def test_the_same_session_is_never_saved_twice(client, auth):
    body = payload()
    first = client.post("/api/sessions", json=body, headers=auth)
    again = client.post("/api/sessions", json=body, headers=auth)
    assert first.status_code == 201 and again.status_code == 200
    assert first.json()["id"] == again.json()["id"]
    assert client.get("/api/sessions", headers=auth).json()["total"] == 1


def test_duplicate_check_ignores_microseconds(client, auth):
    body = payload()
    body["started_at"] = body["started_at"].replace("Z", ".123456Z")  # more precise than MongoDB stores
    body["ended_at"] = body["ended_at"].replace("Z", ".654321Z")
    assert client.post("/api/sessions", json=body, headers=auth).status_code == 201
    body["started_at"] = body["started_at"].replace(".123456Z", ".123999Z")  # same millisecond
    assert client.post("/api/sessions", json=body, headers=auth).status_code == 200


def test_same_times_for_two_users_are_two_sessions(client):
    a, b = make_user(client, "Asha", "asha@test.com"), make_user(client, "Bala", "bala@test.com")
    body = payload()
    assert client.post("/api/sessions", json=body, headers=a).status_code == 201
    assert client.post("/api/sessions", json=body, headers=b).status_code == 201


# ---------- validation ----------
def test_validation(client, auth):
    def post(**changes):
        return client.post("/api/sessions", json={**payload(), **changes}, headers=auth).status_code

    assert post(minutes=0) == 422
    assert post(minutes=481) == 422
    assert post(minutes="abc") == 422
    assert post(date="10-03-2027") == 422
    assert post(date="2027-13-40") == 422
    assert post(started_at="yesterday") == 422
    body = payload()
    assert client.post("/api/sessions", json={k: v for k, v in body.items() if k != "date"}, headers=auth).status_code == 422


def test_start_must_be_before_end(client, auth):
    body = payload()
    body["started_at"], body["ended_at"] = body["ended_at"], body["started_at"]
    assert client.post("/api/sessions", json=body, headers=auth).status_code == 422
    body["started_at"] = body["ended_at"]  # zero length
    assert client.post("/api/sessions", json=body, headers=auth).status_code == 422


def test_minutes_cannot_be_longer_than_the_time_between_start_and_end(client, auth):
    assert client.post("/api/sessions", json=payload(minutes=60, wall=10), headers=auth).status_code == 422
    # A pause makes the time between start and end LONGER than the minutes studied. That is fine.
    assert client.post("/api/sessions", json=payload(minutes=25, wall=40, ago=100), headers=auth).status_code == 201
    # One minute of rounding is allowed.
    assert client.post("/api/sessions", json=payload(minutes=11, wall=10, ago=200), headers=auth).status_code == 201


def test_session_cannot_end_in_the_future(client, auth):
    assert client.post("/api/sessions", json=payload(ago=-30), headers=auth).status_code == 422
    # a few minutes of clock difference between the phone and the server are fine
    assert client.post("/api/sessions", json=payload(ago=-2), headers=auth).status_code == 201


def test_date_must_match_the_end_time(client, auth):
    body = payload()
    ended = datetime.fromisoformat(body["ended_at"].replace("Z", "+00:00"))
    one_day_off = (ended + timedelta(days=1)).date().isoformat()  # a time zone can be a day away from UTC
    two_days_off = (ended + timedelta(days=2)).date().isoformat()
    assert client.post("/api/sessions", json={**body, "date": one_day_off}, headers=auth).status_code == 201
    assert client.post("/api/sessions", json={**payload(ago=50), "date": two_days_off}, headers=auth).status_code == 422


def test_times_without_a_zone_are_taken_as_utc(client, auth):
    body = payload()
    body["started_at"] = body["started_at"].replace("Z", "")
    body["ended_at"] = body["ended_at"].replace("Z", "")
    r = client.post("/api/sessions", json=body, headers=auth)
    assert r.status_code == 201 and r.json()["ended_at"].startswith(body["ended_at"])


def test_session_limit(client, auth, monkeypatch):
    monkeypatch.setattr(sessions_routes, "MAX_SESSIONS_PER_USER", 2)
    save(client, auth, ago=100)
    save(client, auth, ago=50)
    r = client.post("/api/sessions", json=payload(ago=10), headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- linking to topic / subject ----------
def test_topic_fills_in_subject_and_names(client, auth):
    _, subject, topic = add_syllabus(client, auth)
    s = save(client, auth, topic_id=topic["id"])
    assert s["topic_id"] == topic["id"] and s["subject_id"] == subject["id"]
    assert s["topic_name"] == "Preamble" and s["subject_name"] == "Polity"

    only_subject = save(client, auth, subject_id=subject["id"], ago=60)
    assert only_subject["topic_id"] is None and only_subject["subject_name"] == "Polity"


def test_saving_a_session_sets_last_studied_at_but_never_moves_it_back(client, auth):
    _, subject, topic = add_syllabus(client, auth)
    assert topic_last_studied(client, auth, subject["id"]) is None

    recent = save(client, auth, topic_id=topic["id"], ago=10)
    assert topic_last_studied(client, auth, subject["id"]) == datetime.fromisoformat(recent["ended_at"].replace("Z", "+00:00"))

    save(client, auth, topic_id=topic["id"], ago=500)  # an older session saved later (e.g. after being offline)
    assert topic_last_studied(client, auth, subject["id"]) == datetime.fromisoformat(recent["ended_at"].replace("Z", "+00:00"))


def test_topic_must_belong_to_subject(client, auth):
    exam, _, topic = add_syllabus(client, auth)
    other = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "History"}, headers=auth).json()
    r = client.post("/api/sessions", json=payload(subject_id=other["id"], topic_id=topic["id"]), headers=auth)
    assert r.status_code == 400


def test_linking_to_missing_topic_or_subject_gives_404(client, auth):
    assert client.post("/api/sessions", json=payload(topic_id=FAKE_ID), headers=auth).status_code == 404
    assert client.post("/api/sessions", json=payload(topic_id="bad"), headers=auth).status_code == 404
    assert client.post("/api/sessions", json=payload(subject_id=FAKE_ID), headers=auth).status_code == 404


# ---------- list ----------
def test_list_newest_first_with_paging(client, auth):
    for i, ago in enumerate([300, 200, 100, 50, 20]):  # oldest first
        save(client, auth, minutes=10 + i, ago=ago)
    first = client.get("/api/sessions", params={"limit": 2}, headers=auth).json()
    second = client.get("/api/sessions", params={"limit": 2, "skip": 2}, headers=auth).json()
    third = client.get("/api/sessions", params={"limit": 2, "skip": 4}, headers=auth).json()
    assert first["total"] == second["total"] == third["total"] == 5
    assert [s["minutes"] for s in first["items"] + second["items"] + third["items"]] == [14, 13, 12, 11, 10]
    assert client.get("/api/sessions", params={"limit": 51}, headers=auth).status_code == 422
    assert client.get("/api/sessions", params={"skip": -1}, headers=auth).status_code == 422


def test_list_shows_names(client, auth):
    _, _, topic = add_syllabus(client, auth)
    save(client, auth, topic_id=topic["id"], ago=30)
    save(client, auth, ago=10)
    items = client.get("/api/sessions", headers=auth).json()["items"]
    assert [i["topic_name"] for i in items] == [None, "Preamble"]
    assert [i["subject_name"] for i in items] == [None, "Polity"]


# ---------- delete ----------
def test_delete_session(client, auth):
    s = save(client, auth)
    assert client.delete(f"/api/sessions/{s['id']}", headers=auth).status_code == 204
    assert client.get("/api/sessions", headers=auth).json() == {"items": [], "total": 0}
    assert client.delete(f"/api/sessions/{s['id']}", headers=auth).status_code == 404


@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_session_ids_return_404(client, auth, bad_id):
    assert client.delete(f"/api/sessions/{bad_id}", headers=auth).status_code == 404


# ---------- deleting syllabus items keeps the sessions ----------
def test_deleting_topic_keeps_session_and_subject(client, auth):
    _, subject, topic = add_syllabus(client, auth)
    s = save(client, auth, topic_id=topic["id"])
    client.delete(f"/api/topics/{topic['id']}", headers=auth)
    got = client.get("/api/sessions", headers=auth).json()["items"][0]
    assert got["id"] == s["id"] and got["topic_id"] is None and got["subject_id"] == subject["id"]


def test_deleting_subject_keeps_sessions_unlinked(client, auth):
    _, subject, topic = add_syllabus(client, auth)
    save(client, auth, topic_id=topic["id"], ago=60)
    save(client, auth, subject_id=subject["id"], ago=10)
    client.delete(f"/api/subjects/{subject['id']}", headers=auth)
    items = client.get("/api/sessions", headers=auth).json()["items"]
    assert len(items) == 2 and all(i["subject_id"] is None and i["topic_id"] is None for i in items)


def test_deleting_exam_keeps_sessions_unlinked(client, auth):
    exam, _, topic = add_syllabus(client, auth)
    save(client, auth, topic_id=topic["id"], ago=60)
    save(client, auth, ago=10)
    client.delete(f"/api/exams/{exam['id']}", headers=auth)
    items = client.get("/api/sessions", headers=auth).json()["items"]
    assert len(items) == 2 and all(i["subject_id"] is None and i["topic_id"] is None for i in items)


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_sessions(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")

    _, subject, topic = add_syllabus(client, a)
    session = save(client, a, topic_id=topic["id"])

    # Bob sees nothing and can't delete it (404, so he can't tell the id exists)
    assert client.get("/api/sessions", headers=b).json() == {"items": [], "total": 0}
    assert client.delete(f"/api/sessions/{session['id']}", headers=b).status_code == 404

    # Bob can't link a session to Alice's topic or subject
    assert client.post("/api/sessions", json=payload(topic_id=topic["id"]), headers=b).status_code == 404
    assert client.post("/api/sessions", json=payload(subject_id=subject["id"]), headers=b).status_code == 404

    # Alice's session and her topic are unchanged
    items = client.get("/api/sessions", headers=a).json()["items"]
    assert [i["id"] for i in items] == [session["id"]]
