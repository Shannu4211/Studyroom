"""Current affairs tests. Run with:  pytest -q"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import current_affairs as ca_routes
from app.schemas.current_affairs import MAX_SUMMARY_CHARS

FAKE_ID = "64b000000000000000000000"
URL = "/api/current-affairs"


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


def add(client, auth, title="News", day="2027-03-10", category="polity", **extra):
    time.sleep(0.005)  # timestamps have millisecond precision; keeps same-day order predictable
    r = client.post(URL, json={"title": title, "date": day, "category": category, **extra}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def listing(client, auth, **params):
    r = client.get(URL, params=params, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def titles(client, auth, **params):
    return [e["title"] for e in listing(client, auth, **params)["items"]]


def add_syllabus(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Federalism"}, headers=auth).json()
    return exam, subject, topic


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.get(URL).status_code == 401
    assert client.post(URL, json={"title": "x", "date": "2027-03-10", "category": "polity"}).status_code == 401
    assert client.patch(f"{URL}/{FAKE_ID}", json={"title": "x"}).status_code == 401
    assert client.delete(f"{URL}/{FAKE_ID}").status_code == 401


# ---------- CRUD ----------
def test_entry_crud(client, auth):
    e = add(
        client, auth, "  GST Council meeting  ", category="economy",
        summary="  Rates cut on 12 items.\nNext meeting in June.  ",
        tags=["GST", "gst", "Taxation"], source_url="https://pib.gov.in/release/1",
    )  # fmt: skip
    assert e["title"] == "GST Council meeting" and e["date"] == "2027-03-10" and e["category"] == "economy"
    assert e["summary"] == "Rates cut on 12 items.\nNext meeting in June."  # trimmed, line breaks kept
    assert e["tags"] == ["gst", "taxation"] and e["source_url"] == "https://pib.gov.in/release/1"
    assert e["linked_topic_id"] is None and e["topic_name"] is None

    u = client.patch(f"{URL}/{e['id']}", json={"category": "polity", "date": "2027-03-11", "source_url": ""}, headers=auth)
    assert u.status_code == 200
    assert (u.json()["category"], u.json()["date"], u.json()["source_url"]) == ("polity", "2027-03-11", None)
    assert u.json()["title"] == "GST Council meeting"  # untouched

    assert client.delete(f"{URL}/{e['id']}", headers=auth).status_code == 204
    assert listing(client, auth) == {"items": [], "total": 0}
    assert client.delete(f"{URL}/{e['id']}", headers=auth).status_code == 404


def test_summary_is_optional_and_null_does_not_clear_fields(client, auth):
    e = add(client, auth, "Title only")
    assert e["summary"] == ""
    u = client.patch(f"{URL}/{e['id']}", json={"title": None, "date": None, "category": None, "summary": None}, headers=auth).json()
    assert (u["title"], u["date"], u["category"], u["summary"]) == ("Title only", "2027-03-10", "polity", "")


# ---------- validation and limits ----------
def test_validation(client, auth):
    def post(**changes):
        body = {"title": "x", "date": "2027-03-10", "category": "polity", **changes}
        return client.post(URL, json=body, headers=auth).status_code

    assert post(title="  ") == 422
    assert post(date="10-03-2027") == 422
    assert post(date="2027-02-30") == 422
    assert post(category="cricket") == 422
    assert post(summary="s" * (MAX_SUMMARY_CHARS + 1)) == 422
    assert post(summary="s" * MAX_SUMMARY_CHARS) == 201
    assert post(source_url="javascript:alert(1)") == 422
    assert post(source_url="pib.gov.in") == 422
    assert post(tags=[f"t{i}" for i in range(11)]) == 422
    assert client.post(URL, json={"title": "x", "category": "polity"}, headers=auth).status_code == 422  # date needed
    assert client.post(URL, json={"title": "x", "date": "2027-03-10"}, headers=auth).status_code == 422  # category needed


@pytest.mark.parametrize(
    "category",
    ["polity", "economy", "ir", "environment", "sci_tech", "history_culture", "geography", "social", "security", "schemes", "reports", "awards_sports", "other"],
)
def test_every_category_is_accepted(client, auth, category):
    assert add(client, auth, category=category)["category"] == category


def test_entry_limit(client, auth, monkeypatch):
    monkeypatch.setattr(ca_routes, "MAX_ENTRIES_PER_USER", 2)
    add(client, auth, "A")
    add(client, auth, "B")
    r = client.post(URL, json={"title": "C", "date": "2027-03-10", "category": "polity"}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- list: order, filters, search, paging ----------
def test_newest_news_day_first_and_same_day_newest_added_first(client, auth):
    add(client, auth, "Old", day="2027-03-01")
    add(client, auth, "Today first", day="2027-03-10")
    add(client, auth, "Today second", day="2027-03-10")
    add(client, auth, "Added late about an old day", day="2027-03-05")
    assert titles(client, auth) == ["Today second", "Today first", "Added late about an old day", "Old"]


def test_date_range(client, auth):
    for day in ("2027-03-01", "2027-03-05", "2027-03-10", "2027-03-11"):
        add(client, auth, day, day=day)
    assert titles(client, auth, **{"from": "2027-03-05", "to": "2027-03-10"}) == ["2027-03-10", "2027-03-05"]  # both ends included
    assert titles(client, auth, **{"from": "2027-03-10"}) == ["2027-03-11", "2027-03-10"]
    assert titles(client, auth, to="2027-03-01") == ["2027-03-01"]
    assert client.get(URL, params={"from": "2027-03-10", "to": "2027-03-01"}, headers=auth).status_code == 400
    assert client.get(URL, params={"from": "yesterday"}, headers=auth).status_code == 422


def test_search_and_filters(client, auth):
    _, _, topic = add_syllabus(client, auth)
    add(client, auth, "Inter-State council meets", category="polity", linked_topic_id=topic["id"], tags=["federalism"])
    add(client, auth, "Repo rate unchanged", category="economy", summary="The RBI kept the repo rate at 6.5%.", tags=["rbi"])
    add(client, auth, "Ramsar sites added", category="environment", tags=["wetlands"])

    assert titles(client, auth, q="repo") == ["Repo rate unchanged"]  # title
    assert titles(client, auth, q="RBI KEPT") == ["Repo rate unchanged"]  # summary, any case
    assert titles(client, auth, q="wetland") == ["Ramsar sites added"]  # tags
    assert titles(client, auth, q="6.5%") == ["Repo rate unchanged"]  # special characters are plain text
    assert titles(client, auth, category="environment") == ["Ramsar sites added"]
    assert titles(client, auth, tag="RBI") == ["Repo rate unchanged"]
    assert titles(client, auth, topic_id=topic["id"]) == ["Inter-State council meets"]
    assert client.get(URL, params={"category": "cricket"}, headers=auth).status_code == 422
    assert client.get(URL, params={"topic_id": "bad"}, headers=auth).status_code == 404


def test_paging(client, auth):
    for i in range(5):
        add(client, auth, f"E{i}", day=f"2027-03-0{i + 1}")
    page1 = listing(client, auth, limit=2)
    page2 = listing(client, auth, limit=2, skip=2)
    page3 = listing(client, auth, limit=2, skip=4)
    assert page1["total"] == 5
    assert [e["title"] for e in page1["items"] + page2["items"] + page3["items"]] == ["E4", "E3", "E2", "E1", "E0"]
    assert client.get(URL, params={"limit": 0}, headers=auth).status_code == 422


# ---------- linked topic ----------
def test_linked_topic_shows_topic_and_subject(client, auth):
    _, subject, topic = add_syllabus(client, auth)
    e = add(client, auth, linked_topic_id=topic["id"])
    assert e["linked_topic_id"] == topic["id"] and e["topic_name"] == "Federalism"
    assert e["subject_id"] == subject["id"] and e["subject_name"] == "Polity"

    u = client.patch(f"{URL}/{e['id']}", json={"linked_topic_id": None}, headers=auth).json()
    assert u["linked_topic_id"] is None and u["topic_name"] is None and u["subject_id"] is None
    assert client.patch(f"{URL}/{e['id']}", json={"linked_topic_id": FAKE_ID}, headers=auth).status_code == 404
    assert client.post(URL, json={"title": "x", "date": "2027-03-10", "category": "polity", "linked_topic_id": "bad"}, headers=auth).status_code == 404


@pytest.mark.parametrize("what", ["topic", "subject", "exam"])
def test_deleting_syllabus_items_keeps_entries_unlinked(client, auth, what):
    exam, subject, topic = add_syllabus(client, auth)
    e = add(client, auth, linked_topic_id=topic["id"])
    target = {"topic": f"/api/topics/{topic['id']}", "subject": f"/api/subjects/{subject['id']}", "exam": f"/api/exams/{exam['id']}"}[what]
    assert client.delete(target, headers=auth).status_code == 204
    items = listing(client, auth)["items"]
    assert [i["id"] for i in items] == [e["id"]] and items[0]["linked_topic_id"] is None
    assert listing(client, auth, topic_id=topic["id"])["total"] == 0


# ---------- bad ids ----------
@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_ids_return_404(client, auth, bad_id):
    assert client.patch(f"{URL}/{bad_id}", json={"title": "x"}, headers=auth).status_code == 404
    assert client.delete(f"{URL}/{bad_id}", headers=auth).status_code == 404


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_entries(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    _, _, topic = add_syllabus(client, a)
    e = add(client, a, "Alice secret", linked_topic_id=topic["id"], tags=["mine"])

    assert listing(client, b) == {"items": [], "total": 0}
    assert listing(client, b, q="secret")["total"] == 0
    assert listing(client, b, tag="mine")["total"] == 0
    assert listing(client, b, topic_id=topic["id"])["total"] == 0

    assert client.patch(f"{URL}/{e['id']}", json={"title": "hacked"}, headers=b).status_code == 404
    assert client.delete(f"{URL}/{e['id']}", headers=b).status_code == 404
    body = {"title": "x", "date": "2027-03-10", "category": "polity", "linked_topic_id": topic["id"]}
    assert client.post(URL, json=body, headers=b).status_code == 404  # can't link to Alice's topic

    mine = listing(client, a)["items"]
    assert [x["title"] for x in mine] == ["Alice secret"] and mine[0]["topic_name"] == "Federalism"
