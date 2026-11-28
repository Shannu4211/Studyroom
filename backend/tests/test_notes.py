"""Notes tests. Run with:  pytest -q"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import notes as notes_routes
from app.schemas.notes import MAX_CONTENT_CHARS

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


def add_note(client, auth, title="Note", **extra):
    time.sleep(0.01)  # so "newest first" order is predictable (timestamps have millisecond precision)
    r = client.post("/api/notes", json={"title": title, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def add_syllabus(client, auth):
    """One exam > one subject > two topics. Returns their ids."""
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    t1 = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth).json()
    t2 = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Rights"}, headers=auth).json()
    return exam, subject, t1, t2


def topic_notes_count(client, auth, subject_id, topic_id):
    topics = client.get(f"/api/subjects/{subject_id}/topics", headers=auth).json()
    return next(t for t in topics if t["id"] == topic_id)["notes_count"]


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.get("/api/notes").status_code == 401
    assert client.post("/api/notes", json={}).status_code == 401
    assert client.get(f"/api/notes/{FAKE_ID}").status_code == 401
    assert client.patch(f"/api/notes/{FAKE_ID}", json={"title": "x"}).status_code == 401
    assert client.delete(f"/api/notes/{FAKE_ID}").status_code == 401
    assert client.get("/api/subjects").status_code == 401


# ---------- CRUD ----------
def test_note_crud(client, auth):
    note = add_note(client, auth, "  Preamble notes  ", content="<p>We the <b>people</b> of India</p>", tags=["Polity", " polity ", "UPSC"])
    assert note["title"] == "Preamble notes"  # trimmed
    assert note["content"] == "<p>We the <b>people</b> of India</p>"
    assert note["excerpt"] == "We the people of India"  # tags removed
    assert note["tags"] == ["polity", "upsc"]  # lowercase, no duplicates
    assert note["pinned"] is False
    assert note["created_at"].endswith("Z") or "+00:00" in note["created_at"]  # sent as UTC

    got = client.get(f"/api/notes/{note['id']}", headers=auth).json()
    assert got["content"] == note["content"]

    r = client.patch(f"/api/notes/{note['id']}", json={"content": "<h1>New</h1><p>Text</p>", "pinned": True}, headers=auth)
    assert r.status_code == 200
    assert r.json()["pinned"] is True and r.json()["excerpt"] == "New Text"
    assert r.json()["title"] == "Preamble notes"  # untouched
    assert r.json()["updated_at"] >= note["updated_at"]

    assert client.delete(f"/api/notes/{note['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/notes/{note['id']}", headers=auth).status_code == 404


def test_new_note_defaults(client, auth):
    r = client.post("/api/notes", json={}, headers=auth)
    assert r.status_code == 201
    assert r.json()["title"] == "Untitled" and r.json()["content"] == "" and r.json()["tags"] == []


def test_null_does_not_clear_title_or_content(client, auth):
    note = add_note(client, auth, "Keep me", content="<p>x</p>")
    r = client.patch(f"/api/notes/{note['id']}", json={"title": None, "content": None, "pinned": None}, headers=auth)
    assert r.status_code == 200
    assert r.json()["title"] == "Keep me" and r.json()["content"] == "<p>x</p>"


# ---------- validation and limits ----------
def test_validation(client, auth):
    assert client.post("/api/notes", json={"title": "   "}, headers=auth).status_code == 422
    assert client.post("/api/notes", json={"title": "x" * 201}, headers=auth).status_code == 422
    assert client.post("/api/notes", json={"tags": ["x" * 31]}, headers=auth).status_code == 422
    assert client.post("/api/notes", json={"tags": [f"t{i}" for i in range(11)]}, headers=auth).status_code == 422
    # 10 tags is fine
    assert client.post("/api/notes", json={"tags": [f"t{i}" for i in range(10)]}, headers=auth).status_code == 201


def test_content_size_limit(client, auth):
    ok = client.post("/api/notes", json={"content": "a" * MAX_CONTENT_CHARS}, headers=auth)
    assert ok.status_code == 201
    too_big = client.post("/api/notes", json={"content": "a" * (MAX_CONTENT_CHARS + 1)}, headers=auth)
    assert too_big.status_code == 422
    assert client.patch(f"/api/notes/{ok.json()['id']}", json={"content": "a" * (MAX_CONTENT_CHARS + 1)}, headers=auth).status_code == 422


def test_note_count_limit(client, auth, monkeypatch):
    monkeypatch.setattr(notes_routes, "MAX_NOTES_PER_USER", 2)
    add_note(client, auth, "A")
    add_note(client, auth, "B")
    r = client.post("/api/notes", json={"title": "C"}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- list: search, filters, order, pagination ----------
def test_list_has_no_content_and_newest_first(client, auth):
    add_note(client, auth, "First", content="<p>one</p>")
    add_note(client, auth, "Second", content="<p>two</p>")
    data = client.get("/api/notes", headers=auth).json()
    assert data["total"] == 2
    assert [n["title"] for n in data["items"]] == ["Second", "First"]
    assert all("content" not in n for n in data["items"])
    assert data["items"][0]["excerpt"] == "two"


def test_pinned_notes_come_first(client, auth):
    a = add_note(client, auth, "A")
    add_note(client, auth, "B")
    add_note(client, auth, "C")
    client.patch(f"/api/notes/{a['id']}", json={"pinned": True}, headers=auth)  # oldest, but pinned
    titles = [n["title"] for n in client.get("/api/notes", headers=auth).json()["items"]]
    assert titles == ["A", "C", "B"]
    pinned_only = client.get("/api/notes", params={"pinned": True}, headers=auth).json()
    assert [n["title"] for n in pinned_only["items"]] == ["A"]


def test_search_by_title_and_tag(client, auth):
    add_note(client, auth, "Fundamental Rights", tags=["polity"])
    add_note(client, auth, "Monsoon", tags=["geography", "climate"])
    add_note(client, auth, "Budget 2026", tags=["economy"])

    def titles(**params):
        return sorted(n["title"] for n in client.get("/api/notes", params=params, headers=auth).json()["items"])

    assert titles(q="rights") == ["Fundamental Rights"]  # case-insensitive
    assert titles(q="CLIMA") == ["Monsoon"]  # matches a tag
    assert titles(tag="economy") == ["Budget 2026"]
    assert titles(tag="Economy") == ["Budget 2026"]  # tag filter ignores case
    assert titles(tag="eco") == []  # tag filter is exact
    assert titles(q="nothing here") == []
    assert titles(q=".*") == []  # special characters are not treated as a pattern


def test_filter_by_subject_and_topic(client, auth):
    _, subject, t1, t2 = add_syllabus(client, auth)
    add_note(client, auth, "On preamble", topic_id=t1["id"])
    add_note(client, auth, "On rights", topic_id=t2["id"])
    add_note(client, auth, "On polity", subject_id=subject["id"])
    add_note(client, auth, "Loose")

    def titles(**params):
        return sorted(n["title"] for n in client.get("/api/notes", params=params, headers=auth).json()["items"])

    assert titles(subject_id=subject["id"]) == ["On polity", "On preamble", "On rights"]
    assert titles(topic_id=t1["id"]) == ["On preamble"]
    assert titles(subject_id=subject["id"], q="rights") == ["On rights"]


def test_pagination(client, auth):
    for i in range(5):
        add_note(client, auth, f"N{i}")
    page1 = client.get("/api/notes", params={"limit": 2}, headers=auth).json()
    page2 = client.get("/api/notes", params={"limit": 2, "skip": 2}, headers=auth).json()
    page3 = client.get("/api/notes", params={"limit": 2, "skip": 4}, headers=auth).json()
    assert page1["total"] == page2["total"] == page3["total"] == 5
    assert [n["title"] for n in page1["items"] + page2["items"] + page3["items"]] == ["N4", "N3", "N2", "N1", "N0"]
    assert client.get("/api/notes", params={"limit": 51}, headers=auth).status_code == 422
    assert client.get("/api/notes", params={"skip": -1}, headers=auth).status_code == 422


def test_filter_with_bad_id_gives_404(client, auth):
    assert client.get("/api/notes", params={"subject_id": "nope"}, headers=auth).status_code == 404
    assert client.get("/api/notes", params={"topic_id": "nope"}, headers=auth).status_code == 404


# ---------- linking to subject / topic ----------
def test_topic_fills_in_subject(client, auth):
    _, subject, t1, _ = add_syllabus(client, auth)
    note = add_note(client, auth, topic_id=t1["id"])
    assert note["topic_id"] == t1["id"] and note["subject_id"] == subject["id"]


def test_topic_must_belong_to_subject(client, auth):
    exam, subject, t1, _ = add_syllabus(client, auth)
    other = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "History"}, headers=auth).json()
    r = client.post("/api/notes", json={"title": "x", "subject_id": other["id"], "topic_id": t1["id"]}, headers=auth)
    assert r.status_code == 400


def test_unlink_and_change_subject(client, auth):
    exam, subject, t1, _ = add_syllabus(client, auth)
    other = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "History"}, headers=auth).json()
    note = add_note(client, auth, topic_id=t1["id"])

    # moving to another subject drops the old topic
    r = client.patch(f"/api/notes/{note['id']}", json={"subject_id": other["id"]}, headers=auth).json()
    assert r["subject_id"] == other["id"] and r["topic_id"] is None
    assert topic_notes_count(client, auth, subject["id"], t1["id"]) == 0

    # unlink completely
    r = client.patch(f"/api/notes/{note['id']}", json={"subject_id": None}, headers=auth).json()
    assert r["subject_id"] is None and r["topic_id"] is None


def test_notes_count_stays_in_sync(client, auth):
    _, subject, t1, t2 = add_syllabus(client, auth)
    n1 = add_note(client, auth, "n1", topic_id=t1["id"])
    add_note(client, auth, "n2", topic_id=t1["id"])
    assert topic_notes_count(client, auth, subject["id"], t1["id"]) == 2

    client.patch(f"/api/notes/{n1['id']}", json={"topic_id": t2["id"]}, headers=auth)  # move to t2
    assert topic_notes_count(client, auth, subject["id"], t1["id"]) == 1
    assert topic_notes_count(client, auth, subject["id"], t2["id"]) == 1

    client.patch(f"/api/notes/{n1['id']}", json={"title": "renamed"}, headers=auth)  # no change in links
    assert topic_notes_count(client, auth, subject["id"], t2["id"]) == 1

    client.delete(f"/api/notes/{n1['id']}", headers=auth)
    assert topic_notes_count(client, auth, subject["id"], t2["id"]) == 0


# ---------- deleting syllabus items keeps the notes ----------
def test_deleting_topic_keeps_note_and_subject_link(client, auth):
    _, subject, t1, _ = add_syllabus(client, auth)
    note = add_note(client, auth, topic_id=t1["id"])
    client.delete(f"/api/topics/{t1['id']}", headers=auth)
    got = client.get(f"/api/notes/{note['id']}", headers=auth).json()
    assert got["topic_id"] is None and got["subject_id"] == subject["id"]


def test_deleting_subject_keeps_notes_unlinked(client, auth):
    _, subject, t1, _ = add_syllabus(client, auth)
    a = add_note(client, auth, "a", topic_id=t1["id"])
    b = add_note(client, auth, "b", subject_id=subject["id"])
    client.delete(f"/api/subjects/{subject['id']}", headers=auth)
    for n in (a, b):
        got = client.get(f"/api/notes/{n['id']}", headers=auth).json()
        assert got["subject_id"] is None and got["topic_id"] is None


def test_deleting_exam_keeps_notes_unlinked(client, auth):
    exam, _, t1, _ = add_syllabus(client, auth)
    note = add_note(client, auth, topic_id=t1["id"])
    unrelated = add_note(client, auth, "Unrelated")
    client.delete(f"/api/exams/{exam['id']}", headers=auth)
    got = client.get(f"/api/notes/{note['id']}", headers=auth).json()
    assert got["subject_id"] is None and got["topic_id"] is None
    assert client.get(f"/api/notes/{unrelated['id']}", headers=auth).status_code == 200
    assert client.get("/api/notes", headers=auth).json()["total"] == 2


# ---------- all subjects (for the dropdown) ----------
def test_list_all_subjects(client, auth):
    exam, subject, _, _ = add_syllabus(client, auth)
    exam2 = client.post("/api/exams", json={"name": "SSC"}, headers=auth).json()
    client.post(f"/api/exams/{exam2['id']}/subjects", json={"name": "Maths"}, headers=auth)
    rows = client.get("/api/subjects", headers=auth).json()
    assert [(r["exam_name"], r["name"]) for r in rows] == [("UPSC", "Polity"), ("SSC", "Maths")]
    assert rows[0]["id"] == subject["id"] and rows[0]["exam_id"] == exam["id"]


# ---------- bad ids -> 404 ----------
@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_note_ids_return_404(client, auth, bad_id):
    assert client.get(f"/api/notes/{bad_id}", headers=auth).status_code == 404
    assert client.patch(f"/api/notes/{bad_id}", json={"title": "x"}, headers=auth).status_code == 404
    assert client.delete(f"/api/notes/{bad_id}", headers=auth).status_code == 404


def test_linking_to_missing_subject_or_topic_gives_404(client, auth):
    assert client.post("/api/notes", json={"subject_id": FAKE_ID}, headers=auth).status_code == 404
    assert client.post("/api/notes", json={"topic_id": "bad"}, headers=auth).status_code == 404


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_notes(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")

    _, subject, topic, _ = add_syllabus(client, a)
    note = add_note(client, a, "Alice secret", content="<p>private</p>", topic_id=topic["id"], tags=["mine"])

    # Bob sees nothing, in lists, searches and filters
    assert client.get("/api/notes", headers=b).json() == {"items": [], "total": 0}
    assert client.get("/api/notes", params={"q": "secret"}, headers=b).json()["total"] == 0
    assert client.get("/api/notes", params={"tag": "mine"}, headers=b).json()["total"] == 0
    assert client.get("/api/subjects", headers=b).json() == []

    # Bob can't read, edit or delete it (404, so he can't tell the id exists)
    assert client.get(f"/api/notes/{note['id']}", headers=b).status_code == 404
    assert client.patch(f"/api/notes/{note['id']}", json={"title": "hacked"}, headers=b).status_code == 404
    assert client.delete(f"/api/notes/{note['id']}", headers=b).status_code == 404

    # Bob can't link his own note to Alice's subject or topic
    assert client.post("/api/notes", json={"subject_id": subject["id"]}, headers=b).status_code == 404
    assert client.post("/api/notes", json={"topic_id": topic["id"]}, headers=b).status_code == 404
    bobs = add_note(client, b, "Bob note")
    assert client.patch(f"/api/notes/{bobs['id']}", json={"topic_id": topic["id"]}, headers=b).status_code == 404

    # Alice's note and her topic's count are unchanged
    got = client.get(f"/api/notes/{note['id']}", headers=a).json()
    assert got["title"] == "Alice secret" and got["content"] == "<p>private</p>"
    assert topic_notes_count(client, a, subject["id"], topic["id"]) == 1
