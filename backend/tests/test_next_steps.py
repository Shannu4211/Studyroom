"""Update #20: "What to study next" on the Dashboard. Run with:  pytest -q"""
from datetime import datetime, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.core import priority as priority_module
from app.core.catalog import CatalogExam
from app.main import app
from app.routes import catalog as catalog_routes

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


def steps(client, auth, today=TODAY):
    r = client.get("/api/dashboard", params={"today": today}, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()["next_steps"]


def exam(client, auth, name="UPSC", exam_date=None):
    return client.post("/api/exams", json={"name": name, "exam_date": exam_date}, headers=auth).json()


def subject(client, auth, exam_id, name="Polity"):
    return client.post(f"/api/exams/{exam_id}/subjects", json={"name": name}, headers=auth).json()


def topic(client, auth, subject_id, name, **changes):
    t = client.post(f"/api/subjects/{subject_id}/topics", json={"name": name}, headers=auth).json()
    if changes:
        t = client.patch(f"/api/topics/{t['id']}", json=changes, headers=auth).json()
    return t


def mock(client, auth, sections, day=TODAY):
    total = sum(s["total_marks"] for s in sections)
    body = {
        "name": "Mock",
        "date": day,
        "total_marks": total,
        "scored_marks": sum(s["scored_marks"] for s in sections),
        "attempted": 0,
        "correct": 0,
        "wrong": 0,
        "sections": sections,
    }
    r = client.post("/api/mock-tests", json=body, headers=auth)
    assert r.status_code == 201, r.text


def test_nothing_to_suggest_for_a_new_user(client, auth):
    assert steps(client, auth) == []


def test_revisions_due_come_first_with_how_late_they_are(client, auth):
    s = subject(client, auth, exam(client, auth)["id"])
    topic(client, auth, s["id"], "Preamble", status="done", today="2027-03-05")  # revision due 03-06
    topic(client, auth, s["id"], "Parliament", status="done", today="2027-03-09")  # due 03-10 = today
    topic(client, auth, s["id"], "Courts", status="done", today="2027-03-10")  # due tomorrow: not yet
    got = steps(client, auth)
    assert [(x["kind"], x["topic_name"], x["reason"]) for x in got] == [
        ("revise", "Preamble", "Revision overdue by 4 days"),
        ("revise", "Parliament", "Revision due today"),
    ]
    assert got[0]["subject_name"] == "Polity" and got[0]["exam_name"] == "UPSC"


def test_at_most_two_revisions(client, auth):
    s = subject(client, auth, exam(client, auth)["id"])
    for i in range(4):
        topic(client, auth, s["id"], f"T{i}", status="done", today="2027-03-01")
    assert [x["kind"] for x in steps(client, auth)] == ["revise", "revise"]


def test_weakest_mock_subject_suggests_its_best_topic(client, auth):
    e = exam(client, auth)
    polity, economy = subject(client, auth, e["id"], "Polity"), subject(client, auth, e["id"], "Economy")
    topic(client, auth, polity["id"], "Preamble")
    topic(client, auth, economy["id"], "Inflation")
    topic(client, auth, economy["id"], "Banking", priority="high")  # High beats syllabus order
    topic(client, auth, economy["id"], "Budget", status="done")  # done topics are never suggested
    mock(client, auth, [
        {"name": "Polity", "subject_id": polity["id"], "total_marks": 50, "scored_marks": 40},  # 80%: fine
        {"name": "Economy", "subject_id": economy["id"], "total_marks": 50, "scored_marks": 15},  # 30%
    ])
    mock(client, auth, [{"name": "Economy", "subject_id": economy["id"], "total_marks": 50, "scored_marks": 25}])  # 50%
    weak = [x for x in steps(client, auth) if x["kind"] == "weak"]
    assert len(weak) == 1
    assert weak[0]["topic_name"] == "Banking"
    assert weak[0]["reason"] == "Economy averaged 40% in your last 2 mock tests"


def test_an_in_progress_topic_is_finished_first_in_a_weak_subject(client, auth):
    e = exam(client, auth)
    economy = subject(client, auth, e["id"], "Economy")
    topic(client, auth, economy["id"], "Banking", priority="high")
    topic(client, auth, economy["id"], "Inflation", status="in_progress")
    mock(client, auth, [{"name": "Economy", "subject_id": economy["id"], "total_marks": 50, "scored_marks": 10}])
    assert [x["topic_name"] for x in steps(client, auth) if x["kind"] == "weak"] == ["Inflation"]


def test_no_weak_subject_when_every_subject_is_50_percent_or_more(client, auth):
    e = exam(client, auth)
    polity = subject(client, auth, e["id"])
    topic(client, auth, polity["id"], "Preamble")
    mock(client, auth, [{"name": "Polity", "subject_id": polity["id"], "total_marks": 50, "scored_marks": 25}])
    assert [x for x in steps(client, auth) if x["kind"] == "weak"] == []


def test_a_topic_left_in_progress_for_over_a_week(client, auth, fake_db):
    s = subject(client, auth, exam(client, auth)["id"])
    old = topic(client, auth, s["id"], "Preamble", status="in_progress")
    recent = topic(client, auth, s["id"], "Parliament", status="in_progress")
    topics = fake_db._db["topics"]
    topics.update_one({"_id": ObjectId(old["id"])}, {"$set": {"last_studied_at": datetime(2027, 2, 20, tzinfo=timezone.utc)}})
    topics.update_one({"_id": ObjectId(recent["id"])}, {"$set": {"last_studied_at": datetime(2027, 3, 8, tzinfo=timezone.utc)}})
    got = steps(client, auth)
    assert [(x["kind"], x["topic_name"], x["reason"]) for x in got] == [
        ("stalled", "Preamble", "In progress, not touched for 18 days")
    ]


def test_high_priority_topics_of_the_nearest_exam(client, auth):
    later = exam(client, auth, "Later exam", "2027-12-01")
    sooner = exam(client, auth, "Sooner exam", "2027-04-24")
    topic(client, auth, subject(client, auth, later["id"])["id"], "Not this one", priority="high")
    s = subject(client, auth, sooner["id"])
    topic(client, auth, s["id"], "Medium one", priority="medium")
    topic(client, auth, s["id"], "Finished", priority="high", status="done", today=TODAY)  # only not-started ones
    topic(client, auth, s["id"], "First", priority="high")
    topic(client, auth, s["id"], "Second", priority="high")
    got = steps(client, auth)
    assert [(x["kind"], x["topic_name"], x["exam_name"]) for x in got] == [
        ("high", "First", "Sooner exam"),
        ("high", "Second", "Sooner exam"),
    ]
    assert got[0]["reason"] == "High priority, not started · exam in 45 days"


def test_library_suggestions_count_as_high(client, auth, monkeypatch):
    library = {
        "demo": CatalogExam.model_validate(
            {
                "id": "demo", "name": "Demo", "short_name": "Demo", "category": "ssc",
                "conducting_body": "D", "description": "D", "eligibility": "D",
                "official_url": "https://example.gov.in", "last_verified": "2026-12-12", "version": 1,
                "stages": [{"name": "Only"}],
                "subjects": [{"name": "Maths", "topics": ["Algebra", "Geometry"], "high_priority": ["Geometry"]}],
            }
        )
    }
    monkeypatch.setattr(catalog_routes, "get_catalog", lambda: library)
    monkeypatch.setattr(priority_module, "get_catalog", lambda: library)
    client.post("/api/catalog/exams/demo/add", json={}, headers=auth)
    assert [(x["kind"], x["topic_name"]) for x in steps(client, auth)] == [("high", "Geometry")]


def test_no_topic_twice_and_at_most_five(client, auth):
    s = subject(client, auth, exam(client, auth, "UPSC", "2027-06-01")["id"])
    # Overdue AND High AND not started can't happen together (a revision means it's done), so use
    # a weak-subject topic that is also High: it must appear once only.
    t = topic(client, auth, s["id"], "Preamble", priority="high")
    mock(client, auth, [{"name": "Polity", "subject_id": s["id"], "total_marks": 50, "scored_marks": 5}])
    got = steps(client, auth)
    assert [x["topic_id"] for x in got].count(t["id"]) == 1 and got[0]["kind"] == "weak"
    for i in range(8):
        topic(client, auth, s["id"], f"H{i}", priority="high")
    assert len(steps(client, auth)) == 5


def test_users_only_get_their_own_suggestions(client, auth):
    s = subject(client, auth, exam(client, auth)["id"])
    topic(client, auth, s["id"], "Preamble", status="done", today="2027-03-01")
    topic(client, auth, s["id"], "Rights", priority="high")
    other = make_user(client, "Sita", "sita@test.com")
    assert steps(client, other) == []
