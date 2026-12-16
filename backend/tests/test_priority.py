"""Update #18: topic priorities (High / Medium / Low). Run with:  pytest -q"""
import json

import pytest
from fastapi.testclient import TestClient

from app.core import priority as priority_module
from app.core.catalog import CatalogError, CatalogExam, get_catalog, load_catalog
from app.main import app
from app.routes import catalog as catalog_routes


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


def _demo(**subject_changes) -> dict:
    """A tiny library exam: Maths (with suggestions) and English (without)."""
    maths = {
        "name": "Maths",
        "topics": ["Algebra", "Geometry", "Trigonometry", "Statistics"],
        "high_priority": ["Algebra"],
        "low_priority": ["Statistics"],
    }
    maths.update(subject_changes)
    return {
        "id": "demo",
        "name": "Demo Exam",
        "short_name": "Demo",
        "category": "ssc",
        "conducting_body": "Demo Commission",
        "description": "A demo.",
        "eligibility": "Anyone.",
        "official_url": "https://example.gov.in",
        "last_verified": "2026-12-12",
        "version": 1,
        "stages": [{"name": "Only stage"}],
        "subjects": [maths, {"name": "English", "topics": ["Grammar"]}],
    }


@pytest.fixture
def demo_library(monkeypatch):
    """Swap the real library for the demo exam, in both places that read it."""
    library = {"demo": CatalogExam.model_validate(_demo())}
    monkeypatch.setattr(catalog_routes, "get_catalog", lambda: library)
    monkeypatch.setattr(priority_module, "get_catalog", lambda: library)
    return library


def add_demo(client, auth):
    exam = client.post("/api/catalog/exams/demo/add", json={}, headers=auth).json()
    subjects = client.get(f"/api/exams/{exam['id']}/subjects", headers=auth).json()
    return exam, {s["name"]: s for s in subjects}


def topics(client, auth, subject_id):
    return {t["name"]: t for t in client.get(f"/api/subjects/{subject_id}/topics", headers=auth).json()}


# ---------- the library files ----------
@pytest.mark.parametrize(
    "changes, message",
    [
        ({"high_priority": ["Calculus"]}, 'high_priority: topic "Calculus" is not in subject'),
        ({"low_priority": ["Calculus"]}, 'low_priority: topic "Calculus" is not in subject'),
        ({"high_priority": ["Algebra", "Algebra"]}, "lists a topic twice"),
        ({"low_priority": ["Algebra"]}, "both high and low"),
    ],
)
def test_bad_priorities_in_a_file_are_refused(tmp_path, changes, message):
    (tmp_path / "demo.json").write_text(json.dumps(_demo(**changes)), encoding="utf-8")
    with pytest.raises(CatalogError) as exc:
        load_catalog(tmp_path)
    assert "demo.json" in str(exc.value) and message in str(exc.value)


def test_suggested_priority_rules():
    exam = CatalogExam.model_validate(_demo())
    maths, english = exam.subjects
    assert maths.suggested_priority("Algebra") == "high"
    assert maths.suggested_priority("Statistics") == "low"
    assert maths.suggested_priority("Geometry") == "medium"  # in neither list
    assert english.suggested_priority("Grammar") is None  # no suggestions for this subject


def test_every_library_exam_has_suggested_priorities():
    """Every real exam has suggestions, and a subject's High list never swallows the whole subject."""
    for exam in get_catalog().values():
        high = sum(len(s.high_priority) for s in exam.subjects)
        assert high >= 10, f"{exam.id}: only {high} High topics"
        for s in exam.subjects:
            assert len(s.high_priority) < len(s.topics), f"{exam.id} / {s.name}: every topic is High"


# ---------- the API ----------
def test_library_detail_shows_suggested_priorities(client, auth, demo_library):
    detail = client.get("/api/catalog/exams/demo", headers=auth).json()
    maths = detail["subjects"][0]
    assert maths["high_priority"] == ["Algebra"] and maths["low_priority"] == ["Statistics"]


def test_added_exam_topics_get_suggestions(client, auth, demo_library):
    _, subjects = add_demo(client, auth)
    maths = topics(client, auth, subjects["Maths"]["id"])
    assert (maths["Algebra"]["priority"], maths["Algebra"]["priority_suggested"]) == ("high", True)
    assert maths["Geometry"]["priority"] == "medium"
    assert maths["Statistics"]["priority"] == "low"
    english = topics(client, auth, subjects["English"]["id"])
    assert (english["Grammar"]["priority"], english["Grammar"]["priority_suggested"]) == (None, False)


def test_your_choice_beats_the_suggestion_and_survives_a_rename(client, auth, demo_library):
    _, subjects = add_demo(client, auth)
    algebra = topics(client, auth, subjects["Maths"]["id"])["Algebra"]
    r = client.patch(f"/api/topics/{algebra['id']}", json={"priority": "low"}, headers=auth)
    assert r.status_code == 200
    assert (r.json()["priority"], r.json()["priority_suggested"]) == ("low", False)

    r = client.patch(f"/api/topics/{algebra['id']}", json={"name": "Algebra basics"}, headers=auth)
    assert (r.json()["priority"], r.json()["priority_suggested"]) == ("low", False)
    # Renamed and never chosen: no longer matches a listed topic, so it's Medium like any other.
    statistics = topics(client, auth, subjects["Maths"]["id"])["Statistics"]
    r = client.patch(f"/api/topics/{statistics['id']}", json={"name": "Data handling"}, headers=auth)
    assert (r.json()["priority"], r.json()["priority_suggested"]) == ("medium", True)


def test_changing_only_the_status_keeps_the_suggestion(client, auth, demo_library):
    _, subjects = add_demo(client, auth)
    algebra = topics(client, auth, subjects["Maths"]["id"])["Algebra"]
    r = client.patch(f"/api/topics/{algebra['id']}", json={"status": "done"}, headers=auth)
    assert (r.json()["priority"], r.json()["priority_suggested"]) == ("high", True)


def test_new_topic_in_a_library_subject_gets_no_suggestion_unless_listed(client, auth, demo_library):
    _, subjects = add_demo(client, auth)
    sid = subjects["Maths"]["id"]
    # A topic the library doesn't know: the subject has suggestions, so it's Medium.
    r = client.post(f"/api/subjects/{sid}/topics", json={"name": "Probability"}, headers=auth)
    assert (r.json()["priority"], r.json()["priority_suggested"]) == ("medium", True)


def test_hand_made_exams_have_no_tags_until_you_set_one(client, auth):
    exam = client.post("/api/exams", json={"name": "My exam"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Maths"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Algebra"}, headers=auth).json()
    assert topic["priority"] is None and topic["pyq_count"] == 0
    r = client.patch(f"/api/topics/{topic['id']}", json={"priority": "high"}, headers=auth)
    assert (r.json()["priority"], r.json()["priority_suggested"]) == ("high", False)


@pytest.mark.parametrize("bad", ["urgent", "HIGH", 3, ""])
def test_bad_priority_is_refused(client, auth, bad):
    exam = client.post("/api/exams", json={"name": "X"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "S"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "T"}, headers=auth).json()
    assert client.patch(f"/api/topics/{topic['id']}", json={"priority": bad}, headers=auth).status_code == 422


def test_pyq_counts_are_per_topic_and_per_user(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    sid = subject["id"]
    preamble = client.post(f"/api/subjects/{sid}/topics", json={"name": "Preamble"}, headers=auth).json()
    client.post(f"/api/subjects/{sid}/topics", json={"name": "Parliament"}, headers=auth)
    for _ in range(3):
        client.post("/api/pyqs", json={"year": 2023, "question": "Q?", "topic_id": preamble["id"]}, headers=auth)

    other = make_user(client, "Sita", "sita@test.com")
    # Another user's PYQs can't link to Ravi's topic, so they never count.
    r = client.post("/api/pyqs", json={"year": 2023, "question": "Q?", "topic_id": preamble["id"]}, headers=other)
    assert r.status_code == 404

    listed = topics(client, auth, sid)
    assert listed["Preamble"]["pyq_count"] == 3 and listed["Parliament"]["pyq_count"] == 0


def test_you_cannot_set_another_users_priority(client, auth):
    exam = client.post("/api/exams", json={"name": "X"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "S"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "T"}, headers=auth).json()
    other = make_user(client, "Sita", "sita@test.com")
    assert client.patch(f"/api/topics/{topic['id']}", json={"priority": "high"}, headers=other).status_code == 404
    assert client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json()[0]["priority"] is None
