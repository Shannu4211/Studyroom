"""Resource library tests. Run with:  pytest -q"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import resources as resources_routes

FAKE_ID = "64b000000000000000000000"
YT = "https://www.youtube.com/watch?v=abc123"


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


def add(client, auth, title="Resource", url="https://example.com/page", **extra):
    time.sleep(0.005)  # timestamps have millisecond precision; keeps "newest first" predictable
    r = client.post("/api/resources", json={"title": title, "url": url, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def listing(client, auth, **params):
    r = client.get("/api/resources", params=params, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def titles(client, auth, **params):
    return [r["title"] for r in listing(client, auth, **params)["items"]]


def add_syllabus(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    t1 = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth).json()
    t2 = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Rights"}, headers=auth).json()
    return exam, subject, t1, t2


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.get("/api/resources").status_code == 401
    assert client.post("/api/resources", json={"title": "x", "url": YT}).status_code == 401
    assert client.patch(f"/api/resources/{FAKE_ID}", json={"title": "x"}).status_code == 401
    assert client.delete(f"/api/resources/{FAKE_ID}").status_code == 401


# ---------- CRUD ----------
def test_resource_crud(client, auth):
    r = add(client, auth, "  Laxmikanth lecture  ", YT, type="video", note=" Chapters 1–5 ", tags=["Polity", "polity"])
    assert r["title"] == "Laxmikanth lecture" and r["url"] == YT and r["type"] == "video"
    assert r["note"] == "Chapters 1–5" and r["tags"] == ["polity"]
    assert r["subject_id"] is None and r["topic_id"] is None

    u = client.patch(f"/api/resources/{r['id']}", json={"title": "Lecture 1", "note": None}, headers=auth)
    assert u.status_code == 200
    assert u.json()["title"] == "Lecture 1" and u.json()["note"] is None and u.json()["url"] == YT

    assert client.delete(f"/api/resources/{r['id']}", headers=auth).status_code == 204
    assert listing(client, auth) == {"items": [], "total": 0}
    assert client.delete(f"/api/resources/{r['id']}", headers=auth).status_code == 404


def test_defaults_and_empty_note(client, auth):
    r = add(client, auth, note="   ")
    assert r["type"] == "website" and r["note"] is None and r["tags"] == []


def test_null_does_not_clear_title_type_or_tags(client, auth):
    r = add(client, auth, "Keep", tags=["a"])
    u = client.patch(f"/api/resources/{r['id']}", json={"title": None, "type": None, "tags": None}, headers=auth).json()
    assert (u["title"], u["type"], u["tags"]) == ("Keep", "website", ["a"])


# ---------- links ----------
@pytest.mark.parametrize(
    "bad_url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        "data:text/html,<b>hi</b>",
        "ftp://files.example.com/a.pdf",
        "www.example.com",
        "http://",
        "https://exa mple.com",
        "https://example.com/" + "a" * 2000,
    ],
)
def test_bad_links_are_refused(client, auth, bad_url):
    r = client.post("/api/resources", json={"title": "x", "url": bad_url}, headers=auth)
    assert r.status_code == 422


def test_good_links_are_kept(client, auth):
    assert add(client, auth, url="HTTP://Example.com/A?b=1#c")["url"] == "HTTP://Example.com/A?b=1#c"
    assert add(client, auth, url="  https://example.com/x  ")["url"] == "https://example.com/x"  # trimmed


def test_only_books_can_be_saved_without_a_link(client, auth):
    book = client.post("/api/resources", json={"title": "Laxmikanth", "type": "book"}, headers=auth)
    assert book.status_code == 201 and book.json()["url"] is None
    assert client.post("/api/resources", json={"title": "Site", "type": "website"}, headers=auth).status_code == 422
    assert client.post("/api/resources", json={"title": "Site", "url": ""}, headers=auth).status_code == 422
    assert client.post("/api/resources", json={"title": "Book", "type": "book", "url": ""}, headers=auth).status_code == 201


def test_editing_keeps_the_link_rule(client, auth):
    site = add(client, auth, "Site")
    assert client.patch(f"/api/resources/{site['id']}", json={"url": None}, headers=auth).status_code == 422
    # becoming a book without a link is fine
    r = client.patch(f"/api/resources/{site['id']}", json={"type": "book", "url": ""}, headers=auth)
    assert r.status_code == 200 and r.json()["url"] is None and r.json()["type"] == "book"
    # a book without a link can't become a video without getting a link
    assert client.patch(f"/api/resources/{site['id']}", json={"type": "video"}, headers=auth).status_code == 422
    r = client.patch(f"/api/resources/{site['id']}", json={"type": "video", "url": YT}, headers=auth)
    assert r.status_code == 200 and r.json()["type"] == "video"
    assert client.patch(f"/api/resources/{site['id']}", json={"url": "javascript:x"}, headers=auth).status_code == 422


# ---------- validation and limits ----------
def test_validation(client, auth):
    def post(**body):
        return client.post("/api/resources", json={"title": "x", "url": YT, **body}, headers=auth).status_code

    assert post(title="   ") == 422
    assert post(title="x" * 201) == 422
    assert post(type="podcast") == 422
    assert post(note="n" * 501) == 422
    assert post(note="n" * 500) == 201
    assert post(tags=["x" * 31]) == 422
    assert post(tags=[f"t{i}" for i in range(11)]) == 422


def test_resource_limit(client, auth, monkeypatch):
    monkeypatch.setattr(resources_routes, "MAX_RESOURCES_PER_USER", 2)
    add(client, auth, "A")
    add(client, auth, "B")
    r = client.post("/api/resources", json={"title": "C", "url": YT}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- list: search, filters, order, paging ----------
def test_newest_first_and_paging(client, auth):
    for i in range(5):
        add(client, auth, f"R{i}")
    page1 = listing(client, auth, limit=2)
    page2 = listing(client, auth, limit=2, skip=2)
    page3 = listing(client, auth, limit=2, skip=4)
    assert page1["total"] == 5
    assert [r["title"] for r in page1["items"] + page2["items"] + page3["items"]] == ["R4", "R3", "R2", "R1", "R0"]
    assert client.get("/api/resources", params={"limit": 51}, headers=auth).status_code == 422


def test_search_and_filters(client, auth):
    _, subject, t1, _ = add_syllabus(client, auth)
    add(client, auth, "Preamble video", YT, type="video", topic_id=t1["id"], tags=["polity"])
    add(client, auth, "Budget PDF", "https://example.com/budget.pdf", type="pdf", note="Read the summary first", tags=["economy"])
    add(client, auth, "Polity notes site", subject_id=subject["id"])
    add(client, auth, "Spectrum", None, type="book")

    assert titles(client, auth, q="BUDGET") == ["Budget PDF"]  # title, any case
    assert titles(client, auth, q="summary") == ["Budget PDF"]  # note
    assert titles(client, auth, q="econ") == ["Budget PDF"]  # tags
    assert titles(client, auth, q=".*") == []  # typed text is never a pattern
    assert titles(client, auth, type="book") == ["Spectrum"]
    assert titles(client, auth, tag="Polity") == ["Preamble video"]
    assert titles(client, auth, subject_id=subject["id"]) == ["Polity notes site", "Preamble video"]
    assert titles(client, auth, topic_id=t1["id"]) == ["Preamble video"]
    assert titles(client, auth, type="video", q="preamble") == ["Preamble video"]
    assert client.get("/api/resources", params={"type": "podcast"}, headers=auth).status_code == 422
    assert client.get("/api/resources", params={"subject_id": "bad"}, headers=auth).status_code == 404


# ---------- linking ----------
def test_topic_fills_in_subject_and_names(client, auth):
    _, subject, t1, _ = add_syllabus(client, auth)
    r = add(client, auth, topic_id=t1["id"])
    assert r["topic_id"] == t1["id"] and r["topic_name"] == "Preamble"
    assert r["subject_id"] == subject["id"] and r["subject_name"] == "Polity"


def test_link_rules(client, auth):
    exam, subject, t1, t2 = add_syllabus(client, auth)
    other = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "History"}, headers=auth).json()
    assert client.post("/api/resources", json={"title": "x", "url": YT, "subject_id": other["id"], "topic_id": t1["id"]}, headers=auth).status_code == 400
    assert client.post("/api/resources", json={"title": "x", "url": YT, "topic_id": FAKE_ID}, headers=auth).status_code == 404

    r = add(client, auth, topic_id=t1["id"])
    moved = client.patch(f"/api/resources/{r['id']}", json={"topic_id": t2["id"]}, headers=auth).json()
    assert moved["topic_name"] == "Rights" and moved["subject_id"] == subject["id"]
    other_subject = client.patch(f"/api/resources/{r['id']}", json={"subject_id": other["id"]}, headers=auth).json()
    assert other_subject["subject_name"] == "History" and other_subject["topic_id"] is None  # old topic dropped
    unlinked = client.patch(f"/api/resources/{r['id']}", json={"subject_id": None}, headers=auth).json()
    assert unlinked["subject_id"] is None and unlinked["topic_id"] is None


def test_deleting_syllabus_items_keeps_resources(client, auth):
    exam, subject, t1, _ = add_syllabus(client, auth)
    on_topic = add(client, auth, "On topic", topic_id=t1["id"])
    client.delete(f"/api/topics/{t1['id']}", headers=auth)
    got = listing(client, auth)["items"][0]
    assert got["id"] == on_topic["id"] and got["topic_id"] is None and got["subject_id"] == subject["id"]

    client.delete(f"/api/subjects/{subject['id']}", headers=auth)
    assert listing(client, auth)["items"][0]["subject_id"] is None

    subject2 = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "History"}, headers=auth).json()
    add(client, auth, "On exam", subject_id=subject2["id"])
    client.delete(f"/api/exams/{exam['id']}", headers=auth)
    items = listing(client, auth)["items"]
    assert len(items) == 2 and all(i["subject_id"] is None and i["topic_id"] is None for i in items)


# ---------- bad ids ----------
@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_ids_return_404(client, auth, bad_id):
    assert client.patch(f"/api/resources/{bad_id}", json={"title": "x"}, headers=auth).status_code == 404
    assert client.delete(f"/api/resources/{bad_id}", headers=auth).status_code == 404


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_resources(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    _, subject, topic, _ = add_syllabus(client, a)
    res = add(client, a, "Alice secret", topic_id=topic["id"], tags=["mine"])

    assert listing(client, b) == {"items": [], "total": 0}
    assert listing(client, b, q="secret")["total"] == 0
    assert listing(client, b, tag="mine")["total"] == 0
    assert listing(client, b, topic_id=topic["id"])["total"] == 0

    assert client.patch(f"/api/resources/{res['id']}", json={"title": "hacked"}, headers=b).status_code == 404
    assert client.delete(f"/api/resources/{res['id']}", headers=b).status_code == 404
    assert client.post("/api/resources", json={"title": "x", "url": YT, "topic_id": topic["id"]}, headers=b).status_code == 404
    assert client.post("/api/resources", json={"title": "x", "url": YT, "subject_id": subject["id"]}, headers=b).status_code == 404
    bobs = add(client, b, "Bob's")
    assert client.patch(f"/api/resources/{bobs['id']}", json={"topic_id": topic["id"]}, headers=b).status_code == 404

    mine = listing(client, a)["items"]
    assert [r["title"] for r in mine] == ["Alice secret"] and mine[0]["topic_name"] == "Preamble"
