"""Daily planner tests. Run with:  pytest -q"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import tasks as tasks_routes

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


def add_task(client, auth, title="Task", day="2027-03-10", **extra):
    time.sleep(0.005)  # timestamps have millisecond precision; keeps "oldest first" predictable
    r = client.post("/api/tasks", json={"title": title, "date": day, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def day_tasks(client, auth, first, last=None):
    r = client.get("/api/tasks", params={"from": first, "to": last or first}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def add_syllabus(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth).json()
    return exam, subject, topic


def move(client, auth, up_to, to):
    return client.post("/api/tasks/move-unfinished", json={"up_to_date": up_to, "to_date": to}, headers=auth)


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.get("/api/tasks", params={"from": "2027-03-10", "to": "2027-03-10"}).status_code == 401
    assert client.get("/api/tasks/overdue", params={"today": "2027-03-10"}).status_code == 401
    assert client.post("/api/tasks", json={"title": "x", "date": "2027-03-10"}).status_code == 401
    assert client.patch(f"/api/tasks/{FAKE_ID}", json={"done": True}).status_code == 401
    assert client.delete(f"/api/tasks/{FAKE_ID}").status_code == 401
    assert client.post("/api/tasks/move-unfinished", json={"up_to_date": "2027-03-10", "to_date": "2027-03-11"}).status_code == 401


# ---------- CRUD ----------
def test_task_crud(client, auth):
    task = add_task(client, auth, "  Read Laxmikanth ch. 1  ")
    assert task["title"] == "Read Laxmikanth ch. 1"  # trimmed
    assert task["date"] == "2027-03-10"
    assert task["done"] is False and task["priority"] == "medium"
    assert task["topic_id"] is None and task["topic_name"] is None

    r = client.patch(f"/api/tasks/{task['id']}", json={"done": True, "priority": "high"}, headers=auth)
    assert r.status_code == 200
    assert r.json()["done"] is True and r.json()["priority"] == "high"
    assert r.json()["title"] == "Read Laxmikanth ch. 1"  # untouched

    r = client.patch(f"/api/tasks/{task['id']}", json={"title": "Read ch. 2", "date": "2027-03-12"}, headers=auth)
    assert r.json()["title"] == "Read ch. 2" and r.json()["date"] == "2027-03-12"
    assert day_tasks(client, auth, "2027-03-10") == []
    assert [t["id"] for t in day_tasks(client, auth, "2027-03-12")] == [task["id"]]

    assert client.delete(f"/api/tasks/{task['id']}", headers=auth).status_code == 204
    assert day_tasks(client, auth, "2027-03-12") == []


def test_null_does_not_clear_required_fields(client, auth):
    task = add_task(client, auth, "Keep me")
    r = client.patch(f"/api/tasks/{task['id']}", json={"title": None, "date": None, "done": None, "priority": None}, headers=auth)
    assert r.status_code == 200
    assert r.json()["title"] == "Keep me" and r.json()["date"] == "2027-03-10" and r.json()["priority"] == "medium"


def test_validation(client, auth):
    def post(**body):
        return client.post("/api/tasks", json=body, headers=auth).status_code

    assert post(title="   ", date="2027-03-10") == 422
    assert post(title="x" * 201, date="2027-03-10") == 422
    assert post(title="x", date="10-03-2027") == 422
    assert post(title="x", date="2027-13-40") == 422
    assert post(title="x", date="20270310") == 422
    assert post(title="x") == 422  # date is required
    assert post(title="x", date="2027-03-10", priority="urgent") == 422
    assert client.patch(f"/api/tasks/{FAKE_ID}", json={"date": "nope"}, headers=auth).status_code == 422


# ---------- list: range and order ----------
def test_list_range_and_order(client, auth):
    add_task(client, auth, "low first created", day="2027-03-10", priority="low")
    add_task(client, auth, "high", day="2027-03-10", priority="high")
    done = add_task(client, auth, "done one", day="2027-03-10", priority="high")
    add_task(client, auth, "medium", day="2027-03-10")
    add_task(client, auth, "next day", day="2027-03-11")
    add_task(client, auth, "outside range", day="2027-03-20")
    client.patch(f"/api/tasks/{done['id']}", json={"done": True}, headers=auth)

    titles = [t["title"] for t in day_tasks(client, auth, "2027-03-10", "2027-03-11")]
    # Unfinished first (high, medium, low), done tasks last, then the next day
    assert titles == ["high", "medium", "low first created", "done one", "next day"]
    assert [t["title"] for t in day_tasks(client, auth, "2027-03-11")] == ["next day"]


def test_list_range_checks(client, auth):
    def get(**params):
        return client.get("/api/tasks", params=params, headers=auth).status_code

    assert get(**{"from": "2027-03-10", "to": "2027-03-09"}) == 400  # from after to
    assert get(**{"from": "2027-03-01", "to": "2027-03-31"}) == 200  # 31 days is the maximum
    assert get(**{"from": "2027-03-01", "to": "2027-04-01"}) == 400  # 32 days
    assert get(**{"from": "bad", "to": "2027-03-10"}) == 422
    assert get(**{"from": "2027-03-10"}) == 422  # 'to' is missing


# ---------- overdue ----------
def test_overdue_lists_unfinished_tasks_before_today(client, auth):
    add_task(client, auth, "old open", day="2027-03-08")
    old_done = add_task(client, auth, "old done", day="2027-03-08")
    add_task(client, auth, "yesterday open", day="2027-03-09")
    add_task(client, auth, "today open", day="2027-03-10")
    add_task(client, auth, "future", day="2027-03-11")
    client.patch(f"/api/tasks/{old_done['id']}", json={"done": True}, headers=auth)

    r = client.get("/api/tasks/overdue", params={"today": "2027-03-10"}, headers=auth)
    assert r.status_code == 200
    assert [t["title"] for t in r.json()] == ["old open", "yesterday open"]  # oldest first
    assert client.get("/api/tasks/overdue", params={"today": "x"}, headers=auth).status_code == 422
    assert client.get("/api/tasks/overdue", headers=auth).status_code == 422


# ---------- move unfinished ----------
def test_move_unfinished(client, auth):
    add_task(client, auth, "old open", day="2027-03-08")
    add_task(client, auth, "today open", day="2027-03-10")
    today_done = add_task(client, auth, "today done", day="2027-03-10")
    add_task(client, auth, "future", day="2027-03-12")
    client.patch(f"/api/tasks/{today_done['id']}", json={"done": True}, headers=auth)

    r = move(client, auth, "2027-03-10", "2027-03-11")
    assert r.status_code == 200 and r.json() == {"moved": 2}

    dates = {t["title"]: t["date"] for t in day_tasks(client, auth, "2027-03-01", "2027-03-31")}
    assert dates == {
        "old open": "2027-03-11",  # overdue tasks are swept along too
        "today open": "2027-03-11",
        "today done": "2027-03-10",  # finished tasks stay where they are
        "future": "2027-03-12",  # later tasks are not touched
    }


def test_move_overdue_to_today(client, auth):
    add_task(client, auth, "old", day="2027-03-08")
    add_task(client, auth, "today", day="2027-03-10")
    # overdue -> today means: everything up to yesterday goes to today
    assert move(client, auth, "2027-03-09", "2027-03-10").json() == {"moved": 1}
    assert [t["title"] for t in day_tasks(client, auth, "2027-03-10")] == ["old", "today"]
    assert client.get("/api/tasks/overdue", params={"today": "2027-03-10"}, headers=auth).json() == []


def test_move_with_nothing_to_move(client, auth):
    r = move(client, auth, "2027-03-10", "2027-03-11")
    assert r.status_code == 200 and r.json() == {"moved": 0}


def test_move_validation(client, auth):
    assert move(client, auth, "2027-03-10", "2027-03-10").status_code == 422  # must move forward
    assert move(client, auth, "2027-03-10", "2027-03-09").status_code == 422
    assert move(client, auth, "2027-03-10", "tomorrow").status_code == 422
    assert move(client, auth, "2027-03-10", "2027-03-11").status_code == 200


# ---------- limits ----------
def test_per_day_limit(client, auth, monkeypatch):
    monkeypatch.setattr(tasks_routes, "MAX_TASKS_PER_DAY", 2)
    add_task(client, auth, "A")
    add_task(client, auth, "B")
    r = client.post("/api/tasks", json={"title": "C", "date": "2027-03-10"}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]

    other = add_task(client, auth, "On another day", day="2027-03-11")  # other days are fine
    # editing a task onto the full day is refused too
    assert client.patch(f"/api/tasks/{other['id']}", json={"date": "2027-03-10"}, headers=auth).status_code == 400
    # but editing something else on a full day is fine
    first = day_tasks(client, auth, "2027-03-10")[0]
    assert client.patch(f"/api/tasks/{first['id']}", json={"done": True}, headers=auth).status_code == 200


def test_moving_into_a_full_day_is_refused(client, auth, monkeypatch):
    monkeypatch.setattr(tasks_routes, "MAX_TASKS_PER_DAY", 2)
    add_task(client, auth, "full 1", day="2027-03-11")
    add_task(client, auth, "full 2", day="2027-03-11")
    add_task(client, auth, "open", day="2027-03-10")
    r = move(client, auth, "2027-03-10", "2027-03-11")
    assert r.status_code == 400
    assert [t["title"] for t in day_tasks(client, auth, "2027-03-10")] == ["open"]  # nothing moved


def test_per_user_limit(client, auth, monkeypatch):
    monkeypatch.setattr(tasks_routes, "MAX_TASKS_PER_USER", 2)
    add_task(client, auth, "A", day="2027-03-10")
    add_task(client, auth, "B", day="2027-03-11")
    r = client.post("/api/tasks", json={"title": "C", "date": "2027-03-12"}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- linking to a topic ----------
def test_topic_link(client, auth):
    _, _, topic = add_syllabus(client, auth)
    task = add_task(client, auth, "Revise preamble", topic_id=topic["id"])
    assert task["topic_id"] == topic["id"] and task["topic_name"] == "Preamble"
    assert day_tasks(client, auth, "2027-03-10")[0]["topic_name"] == "Preamble"

    r = client.patch(f"/api/tasks/{task['id']}", json={"topic_id": None}, headers=auth)  # unlink
    assert r.json()["topic_id"] is None and r.json()["topic_name"] is None

    r = client.patch(f"/api/tasks/{task['id']}", json={"topic_id": topic["id"]}, headers=auth)  # link again
    assert r.json()["topic_name"] == "Preamble"


def test_linking_to_missing_topic_gives_404(client, auth):
    assert client.post("/api/tasks", json={"title": "x", "date": "2027-03-10", "topic_id": FAKE_ID}, headers=auth).status_code == 404
    assert client.post("/api/tasks", json={"title": "x", "date": "2027-03-10", "topic_id": "bad"}, headers=auth).status_code == 404
    task = add_task(client, auth)
    assert client.patch(f"/api/tasks/{task['id']}", json={"topic_id": FAKE_ID}, headers=auth).status_code == 404


def test_deleting_topic_keeps_task_unlinked(client, auth):
    _, _, topic = add_syllabus(client, auth)
    task = add_task(client, auth, topic_id=topic["id"])
    client.delete(f"/api/topics/{topic['id']}", headers=auth)
    got = day_tasks(client, auth, "2027-03-10")
    assert [t["id"] for t in got] == [task["id"]] and got[0]["topic_id"] is None


def test_deleting_subject_keeps_tasks_unlinked(client, auth):
    _, subject, topic = add_syllabus(client, auth)
    add_task(client, auth, topic_id=topic["id"])
    client.delete(f"/api/subjects/{subject['id']}", headers=auth)
    got = day_tasks(client, auth, "2027-03-10")
    assert len(got) == 1 and got[0]["topic_id"] is None


def test_deleting_exam_keeps_tasks_unlinked(client, auth):
    exam, _, topic = add_syllabus(client, auth)
    other_topic_task = add_task(client, auth, "linked", topic_id=topic["id"])
    add_task(client, auth, "plain")
    client.delete(f"/api/exams/{exam['id']}", headers=auth)
    got = {t["title"]: t for t in day_tasks(client, auth, "2027-03-10")}
    assert set(got) == {"linked", "plain"} and got["linked"]["topic_id"] is None
    assert other_topic_task["id"] == got["linked"]["id"]


# ---------- bad ids -> 404 ----------
@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_task_ids_return_404(client, auth, bad_id):
    assert client.patch(f"/api/tasks/{bad_id}", json={"done": True}, headers=auth).status_code == 404
    assert client.delete(f"/api/tasks/{bad_id}", headers=auth).status_code == 404


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_tasks(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")

    _, _, topic = add_syllabus(client, a)
    task = add_task(client, a, "Alice secret", topic_id=topic["id"])
    add_task(client, a, "Alice old", day="2027-03-01")

    # Bob sees nothing
    assert day_tasks(client, b, "2027-03-01", "2027-03-31") == []
    assert client.get("/api/tasks/overdue", params={"today": "2027-03-10"}, headers=b).json() == []

    # Bob can't edit or delete it (404, so he can't tell the id exists)
    assert client.patch(f"/api/tasks/{task['id']}", json={"title": "hacked", "done": True}, headers=b).status_code == 404
    assert client.delete(f"/api/tasks/{task['id']}", headers=b).status_code == 404

    # Bob can't link his own task to Alice's topic
    assert client.post("/api/tasks", json={"title": "x", "date": "2027-03-10", "topic_id": topic["id"]}, headers=b).status_code == 404
    bobs = add_task(client, b, "Bob task")
    assert client.patch(f"/api/tasks/{bobs['id']}", json={"topic_id": topic["id"]}, headers=b).status_code == 404

    # Bob moving "everything" only moves his own tasks
    assert move(client, b, "2027-03-31", "2027-04-01").json() == {"moved": 1}

    # Alice's tasks are unchanged
    got = {t["title"]: t for t in day_tasks(client, a, "2027-03-01", "2027-03-31")}
    assert set(got) == {"Alice secret", "Alice old"}
    assert got["Alice secret"]["done"] is False and got["Alice secret"]["date"] == "2027-03-10"
    assert got["Alice old"]["date"] == "2027-03-01"
