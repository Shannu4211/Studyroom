"""Revision planner (spaced repetition) tests. Run with:  pytest -q"""
from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.core.revision import add_days, after_revision, as_date_str, days_between, schedule_when_done
from app.main import app
from app.routes import revisions as revisions_routes

TODAY = "2027-03-10"
FAKE_ID = "64b000000000000000000000"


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


def add_exam(client, auth, name="UPSC"):
    return client.post("/api/exams", json={"name": name}, headers=auth).json()


def add_subject(client, auth, exam_id, name="Polity"):
    return client.post(f"/api/exams/{exam_id}/subjects", json={"name": name}, headers=auth).json()


def add_topic(client, auth, subject_id, name="Preamble"):
    return client.post(f"/api/subjects/{subject_id}/topics", json={"name": name}, headers=auth).json()


@pytest.fixture
def syllabus(client, auth):
    exam = add_exam(client, auth)
    subject = add_subject(client, auth, exam["id"])
    return exam, subject


def set_status(client, auth, topic_id, status, today=None):
    body = {"status": status} | ({"today": today} if today else {})
    r = client.patch(f"/api/topics/{topic_id}", json=body, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def revise(client, auth, topic_id, today):
    return client.post(f"/api/revisions/{topic_id}/done", json={"today": today}, headers=auth)


def revisions(client, auth, today=TODAY, **params):
    r = client.get("/api/revisions", params={"today": today, **params}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def topic_due_on(client, auth, subject_id, name, due_day):
    """A done topic whose first revision is due on `due_day` (it was finished the day before)."""
    topic = add_topic(client, auth, subject_id, name)
    set_status(client, auth, topic["id"], "done", today=add_days(due_day, -1))
    return topic


def make_legacy_done(fake_db, topic_id):
    """A topic finished before the revision planner existed: done, but no schedule at all."""
    fake_db._db["topics"].update_one(
        {"_id": ObjectId(topic_id)},
        {"$set": {"status": "done", "next_revision_at": None}, "$unset": {"revision_stage": ""}},
    )


def names(items):
    return [i["topic_name"] for i in items]


# ---------- the rules, as plain functions ----------
def test_add_days_handles_month_year_and_leap_days():
    assert add_days("2027-03-10", 1) == "2027-03-11"
    assert add_days("2027-02-28", 1) == "2027-03-01"
    assert add_days("2028-02-28", 1) == "2028-02-29"  # leap year
    assert add_days("2027-12-31", 1) == "2028-01-01"
    assert add_days("2027-11-15", 90) == "2028-02-13"
    assert add_days("2027-03-10", -1) == "2027-03-09"
    assert days_between("2027-03-10", "2027-03-07") == -3
    assert days_between("2027-12-31", "2028-01-01") == 1


def test_schedule_steps_are_1_7_30_90_days_then_finished():
    assert schedule_when_done(TODAY) == {"revision_stage": 0, "next_revision_at": "2027-03-11"}
    assert after_revision(0, TODAY) == {"revision_stage": 1, "next_revision_at": "2027-03-17"}  # +7
    assert after_revision(1, TODAY) == {"revision_stage": 2, "next_revision_at": "2027-04-09"}  # +30
    assert after_revision(2, TODAY) == {"revision_stage": 3, "next_revision_at": "2027-06-08"}  # +90
    assert after_revision(3, TODAY) == {"revision_stage": 4, "next_revision_at": None}  # fully revised
    assert after_revision(4, TODAY) == {"revision_stage": 4, "next_revision_at": None}  # stays finished


def test_old_date_times_are_read_as_dates():
    assert as_date_str("2027-03-10") == "2027-03-10"
    assert as_date_str(datetime(2027, 3, 10, 18, 30, tzinfo=timezone.utc)) == "2027-03-10"
    assert as_date_str(None) is None
    assert as_date_str(42) is None


# ---------- marking a topic done schedules it ----------
def test_marking_done_schedules_the_first_revision_for_the_next_day(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    assert topic["next_revision_at"] is None and topic["revision_stage"] == 0

    t = set_status(client, auth, topic["id"], "done", today=TODAY)
    assert t["next_revision_at"] == "2027-03-11" and t["revision_stage"] == 0


def test_the_browsers_today_decides_the_date(client, auth, syllabus):
    # Late at night in India the server's UTC date can still be "yesterday". The browser's date wins.
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    assert set_status(client, auth, topic["id"], "done", today="2027-12-31")["next_revision_at"] == "2028-01-01"


def test_without_today_the_server_date_is_used(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    t = set_status(client, auth, topic["id"], "done")
    tomorrow_utc = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()
    assert t["next_revision_at"] == tomorrow_utc


def test_marking_done_again_does_not_reschedule(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    set_status(client, auth, topic["id"], "done", today=TODAY)
    assert set_status(client, auth, topic["id"], "done", today="2027-04-01")["next_revision_at"] == "2027-03-11"


def test_leaving_done_clears_the_schedule_and_done_again_starts_over(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    set_status(client, auth, topic["id"], "done", today="2027-03-01")
    revise(client, auth, topic["id"], "2027-03-02")  # one revision finished

    t = set_status(client, auth, topic["id"], "in_progress")
    assert t["next_revision_at"] is None and t["revision_stage"] == 0

    t = set_status(client, auth, topic["id"], "done", today=TODAY)
    assert t["next_revision_at"] == "2027-03-11" and t["revision_stage"] == 0  # from the start again


def test_other_status_changes_and_renames_do_not_schedule(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    assert set_status(client, auth, topic["id"], "in_progress", today=TODAY)["next_revision_at"] is None
    r = client.patch(f"/api/topics/{topic['id']}", json={"name": "New name", "today": TODAY}, headers=auth)
    assert r.json()["next_revision_at"] is None


def test_bad_today_on_topic_update_is_refused(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    r = client.patch(f"/api/topics/{topic['id']}", json={"status": "done", "today": "10-03-2027"}, headers=auth)
    assert r.status_code == 422


def test_old_date_time_values_never_break_the_topic_list(client, auth, syllabus, fake_db):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    fake_db._db["topics"].update_one(
        {"_id": ObjectId(topic["id"])}, {"$set": {"next_revision_at": datetime(2027, 3, 9, 10, 0)}}
    )
    r = client.get(f"/api/subjects/{subject['id']}/topics", headers=auth)
    assert r.status_code == 200 and r.json()[0]["next_revision_at"] == "2027-03-09"


# ---------- marking revisions done ----------
def test_the_whole_revision_journey(client, auth, syllabus):
    _, subject = syllabus
    topic = add_topic(client, auth, subject["id"])
    set_status(client, auth, topic["id"], "done", today="2027-03-01")  # revision 1 due on the 2nd

    steps = [
        ("2027-03-02", 1, "2027-03-09"),  # revision 1 on time: revision 2 in 7 days
        ("2027-03-12", 2, "2027-04-11"),  # revision 2 three days LATE: counted from the day it was done
        ("2027-04-11", 3, "2027-07-10"),  # revision 3: revision 4 in 90 days
        ("2027-07-10", 4, None),  # revision 4: fully revised
    ]
    for day, stage, next_day in steps:
        r = revise(client, auth, topic["id"], day)
        assert r.status_code == 200, r.text
        assert r.json() == {
            "topic_id": topic["id"],
            "revision_stage": stage,
            "next_revision_at": next_day,
            "fully_revised": next_day is None,
        }

    t = client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json()[0]
    assert t["revision_stage"] == 4 and t["next_revision_at"] is None and t["status"] == "done"
    assert t["last_studied_at"] is not None  # revising counts as studying

    # Nothing is left to revise
    r = revise(client, auth, topic["id"], "2027-07-11")
    assert r.status_code == 400 and "No revision" in r.json()["detail"]


def test_a_revision_can_be_done_early(client, auth, syllabus):
    _, subject = syllabus
    topic = topic_due_on(client, auth, subject["id"], "T", "2027-03-15")
    r = revise(client, auth, topic["id"], TODAY)  # 5 days before it is due
    assert r.json()["next_revision_at"] == "2027-03-17"  # 7 days from today


def test_cannot_revise_a_topic_that_is_not_scheduled(client, auth, syllabus, fake_db):
    _, subject = syllabus
    not_done = add_topic(client, auth, subject["id"], "Not done")
    assert revise(client, auth, not_done["id"], TODAY).status_code == 400
    legacy = add_topic(client, auth, subject["id"], "Legacy")
    make_legacy_done(fake_db, legacy["id"])
    assert revise(client, auth, legacy["id"], TODAY).status_code == 400


def test_revise_validation(client, auth, syllabus):
    _, subject = syllabus
    topic = topic_due_on(client, auth, subject["id"], "T", TODAY)
    assert client.post(f"/api/revisions/{topic['id']}/done", json={}, headers=auth).status_code == 422
    assert client.post(f"/api/revisions/{topic['id']}/done", json={"today": "tomorrow"}, headers=auth).status_code == 422
    for bad_id in ("not-an-id", FAKE_ID):
        assert revise(client, auth, bad_id, TODAY).status_code == 404


# ---------- the list ----------
def test_list_splits_overdue_today_and_upcoming(client, auth, syllabus, fake_db):
    exam, subject = syllabus
    topic_due_on(client, auth, subject["id"], "Very late", "2027-03-01")
    topic_due_on(client, auth, subject["id"], "A bit late", "2027-03-08")
    topic_due_on(client, auth, subject["id"], "Today", TODAY)
    topic_due_on(client, auth, subject["id"], "Soon", "2027-03-12")
    topic_due_on(client, auth, subject["id"], "Last day of window", "2027-03-24")  # today + 14
    topic_due_on(client, auth, subject["id"], "Later", "2027-03-25")  # today + 15
    add_topic(client, auth, subject["id"], "Not done")
    legacy = add_topic(client, auth, subject["id"], "Legacy")
    make_legacy_done(fake_db, legacy["id"])
    finished = topic_due_on(client, auth, subject["id"], "Finished", "2027-01-02")
    for day in ("2027-01-02", "2027-01-09", "2027-02-08", "2027-05-09"):
        revise(client, auth, finished["id"], day)

    data = revisions(client, auth)
    assert data["today"] == TODAY and data["days"] == 14
    assert names(data["overdue"]) == ["Very late", "A bit late"]  # oldest first
    assert names(data["due_today"]) == ["Today"]
    assert names(data["upcoming"]) == ["Soon", "Last day of window"]  # soonest first
    assert data["later_count"] == 1
    assert data["fully_revised"] == 1
    assert data["unscheduled"] == 1
    assert data["truncated"] is False

    item = data["overdue"][0]
    assert item["days"] == -9 and item["due_date"] == "2027-03-01"
    assert item["subject_name"] == "Polity" and item["exam_name"] == "UPSC" and item["exam_id"] == exam["id"]
    assert item["revision_number"] == 1 and item["total_revisions"] == 4
    assert data["upcoming"][0]["days"] == 2


def test_revision_number_follows_the_stage(client, auth, syllabus):
    _, subject = syllabus
    topic = topic_due_on(client, auth, subject["id"], "T", "2027-03-02")
    revise(client, auth, topic["id"], "2027-03-02")  # next one (revision 2) due on the 9th
    assert revisions(client, auth)["overdue"][0]["revision_number"] == 2


def test_upcoming_window(client, auth, syllabus):
    _, subject = syllabus
    topic_due_on(client, auth, subject["id"], "In 20 days", "2027-03-30")
    assert revisions(client, auth)["upcoming"] == []
    assert names(revisions(client, auth, days=30)["upcoming"]) == ["In 20 days"]
    assert client.get("/api/revisions", params={"today": TODAY, "days": 0}, headers=auth).status_code == 422
    assert client.get("/api/revisions", params={"today": TODAY, "days": 91}, headers=auth).status_code == 422


def test_list_needs_a_valid_today(client, auth):
    assert client.get("/api/revisions", headers=auth).status_code == 422
    assert client.get("/api/revisions", params={"today": "2027-02-30"}, headers=auth).status_code == 422


def test_filter_by_exam(client, auth, syllabus):
    _, subject = syllabus
    other_exam = add_exam(client, auth, "SSC")
    other_subject = add_subject(client, auth, other_exam["id"], "Maths")
    topic_due_on(client, auth, subject["id"], "UPSC topic", TODAY)
    topic_due_on(client, auth, other_subject["id"], "SSC topic", TODAY)

    assert sorted(names(revisions(client, auth)["due_today"])) == ["SSC topic", "UPSC topic"]  # no filter: both
    assert names(revisions(client, auth, exam_id=other_exam["id"])["due_today"]) == ["SSC topic"]
    assert client.get("/api/revisions", params={"today": TODAY, "exam_id": "bad"}, headers=auth).status_code == 404
    assert client.get("/api/revisions", params={"today": TODAY, "exam_id": FAKE_ID}, headers=auth).status_code == 404


def test_list_is_capped(client, auth, syllabus, monkeypatch):
    monkeypatch.setattr(revisions_routes, "MAX_SCHEDULED", 2)
    _, subject = syllabus
    for i in range(3):
        topic_due_on(client, auth, subject["id"], f"T{i}", f"2027-03-0{i + 1}")
    data = revisions(client, auth)
    assert data["truncated"] is True and names(data["overdue"]) == ["T0", "T1"]


def test_list_is_worked_out_at_query_time(client, auth, syllabus):
    _, subject = syllabus
    topic_due_on(client, auth, subject["id"], "T", "2027-03-12")
    assert names(revisions(client, auth)["upcoming"]) == ["T"]
    assert names(revisions(client, auth, today="2027-03-12")["due_today"]) == ["T"]
    assert names(revisions(client, auth, today="2027-03-20")["overdue"]) == ["T"]


# ---------- scheduling topics finished before the planner ----------
def test_schedule_existing_finished_topics(client, auth, syllabus, fake_db):
    _, subject = syllabus
    legacy = [add_topic(client, auth, subject["id"], f"Legacy {i}") for i in range(2)]
    for t in legacy:
        make_legacy_done(fake_db, t["id"])
    add_topic(client, auth, subject["id"], "Not done")
    scheduled = topic_due_on(client, auth, subject["id"], "Already scheduled", "2027-03-20")
    assert revisions(client, auth)["unscheduled"] == 2

    r = client.post("/api/revisions/schedule-existing", json={"today": TODAY}, headers=auth)
    assert r.status_code == 200 and r.json() == {"scheduled": 2}

    data = revisions(client, auth)
    assert data["unscheduled"] == 0
    assert sorted(names(data["upcoming"])) == ["Already scheduled", "Legacy 0", "Legacy 1"]
    dates = {i["topic_name"]: i["due_date"] for i in data["upcoming"]}
    assert dates["Legacy 0"] == "2027-03-11" and dates["Already scheduled"] == "2027-03-20"  # untouched
    assert scheduled["id"]

    # Running it again does nothing
    assert client.post("/api/revisions/schedule-existing", json={"today": TODAY}, headers=auth).json() == {"scheduled": 0}


def test_schedule_existing_skips_fully_revised_topics_and_can_filter_by_exam(client, auth, syllabus, fake_db):
    _, subject = syllabus
    finished = topic_due_on(client, auth, subject["id"], "Finished", "2027-01-02")
    for day in ("2027-01-02", "2027-01-09", "2027-02-08", "2027-05-09"):
        revise(client, auth, finished["id"], day)
    other_exam = add_exam(client, auth, "SSC")
    other_topic = add_topic(client, auth, add_subject(client, auth, other_exam["id"])["id"], "Other exam")
    make_legacy_done(fake_db, other_topic["id"])
    mine = add_topic(client, auth, subject["id"], "This exam")
    make_legacy_done(fake_db, mine["id"])

    exam_id = syllabus[0]["id"]
    r = client.post("/api/revisions/schedule-existing", json={"today": TODAY, "exam_id": exam_id}, headers=auth)
    assert r.json() == {"scheduled": 1}  # only "This exam"; the fully revised topic is left alone
    assert revisions(client, auth)["unscheduled"] == 1  # "Other exam" still waits
    assert revisions(client, auth)["fully_revised"] == 1
    assert client.post("/api/revisions/schedule-existing", json={"today": "x"}, headers=auth).status_code == 422


# ---------- deleting syllabus items ----------
def test_deleted_topics_leave_the_list(client, auth, syllabus):
    exam, subject = syllabus
    topic = topic_due_on(client, auth, subject["id"], "Topic", TODAY)
    topic_due_on(client, auth, subject["id"], "Subject topic", TODAY)
    client.delete(f"/api/topics/{topic['id']}", headers=auth)
    assert names(revisions(client, auth)["due_today"]) == ["Subject topic"]
    client.delete(f"/api/subjects/{subject['id']}", headers=auth)
    assert revisions(client, auth)["due_today"] == []

    other_subject = add_subject(client, auth, exam["id"], "History")
    topic_due_on(client, auth, other_subject["id"], "Exam topic", TODAY)
    client.delete(f"/api/exams/{exam['id']}", headers=auth)
    assert revisions(client, auth)["due_today"] == []


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_revise_each_others_topics(client, fake_db):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    exam = add_exam(client, a, "Alice exam")
    subject = add_subject(client, a, exam["id"])
    topic = topic_due_on(client, a, subject["id"], "Alice topic", TODAY)
    legacy = add_topic(client, a, subject["id"], "Alice legacy")
    make_legacy_done(fake_db, legacy["id"])

    bob = revisions(client, b)
    assert bob["overdue"] == bob["due_today"] == bob["upcoming"] == []
    assert (bob["fully_revised"], bob["unscheduled"], bob["later_count"]) == (0, 0, 0)

    # Bob can't revise Alice's topic, schedule her topics, or filter by her exam (404: he can't tell they exist)
    assert revise(client, b, topic["id"], TODAY).status_code == 404
    assert client.post("/api/revisions/schedule-existing", json={"today": TODAY}, headers=b).json() == {"scheduled": 0}
    assert client.post("/api/revisions/schedule-existing", json={"today": TODAY, "exam_id": exam["id"]}, headers=b).status_code == 404
    assert client.get("/api/revisions", params={"today": TODAY, "exam_id": exam["id"]}, headers=b).status_code == 404

    # Alice's data is unchanged
    alice = revisions(client, a)
    assert names(alice["due_today"]) == ["Alice topic"] and alice["due_today"][0]["revision_number"] == 1
    assert alice["unscheduled"] == 1


# ---------- update #4: postpone ----------
def postpone(client, auth, topic_id, today, days):
    return client.post(f"/api/revisions/{topic_id}/postpone", json={"today": today, "days": days}, headers=auth)


def test_postpone_moves_an_overdue_revision_and_keeps_its_stage(client, auth, syllabus):
    _, subject = syllabus
    topic = topic_due_on(client, auth, subject["id"], "Late one", "2027-03-02")
    revise(client, auth, topic["id"], "2027-03-02")  # revision 2 now due on the 9th, overdue on the 10th
    r = postpone(client, auth, topic["id"], TODAY, 1)
    assert r.status_code == 200
    assert r.json() == {"topic_id": topic["id"], "revision_stage": 1, "next_revision_at": "2027-03-11", "fully_revised": False}
    data = revisions(client, auth)
    assert data["overdue"] == [] and names(data["upcoming"]) == ["Late one"]
    assert data["upcoming"][0]["revision_number"] == 2  # still the same revision
    assert postpone(client, auth, topic["id"], TODAY, 3).json()["next_revision_at"] == "2027-03-13"


def test_postpone_checks(client, auth, syllabus, fake_db):
    _, subject = syllabus
    topic = topic_due_on(client, auth, subject["id"], "T", TODAY)
    assert postpone(client, auth, topic["id"], TODAY, 0).status_code == 422
    assert postpone(client, auth, topic["id"], TODAY, 31).status_code == 422
    assert postpone(client, auth, topic["id"], "tomorrow", 1).status_code == 422
    not_done = add_topic(client, auth, subject["id"], "Not done")
    assert postpone(client, auth, not_done["id"], TODAY, 1).status_code == 400
    assert postpone(client, auth, FAKE_ID, TODAY, 1).status_code == 404


def test_postpone_only_your_own_topics(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    subject = add_subject(client, a, add_exam(client, a)["id"])
    topic = topic_due_on(client, a, subject["id"], "Alice topic", TODAY)
    assert postpone(client, b, topic["id"], TODAY, 3).status_code == 404
    assert revisions(client, a)["due_today"][0]["due_date"] == TODAY  # unchanged
