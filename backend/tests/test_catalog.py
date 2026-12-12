"""Exam library: browse ready-made syllabi and add one to your exams. Run with:  pytest -q"""
import json

import pytest
from fastapi.testclient import TestClient

from app.core.catalog import CatalogError, get_catalog, load_catalog
from app.main import app
from app.routes import syllabus as syllabus_routes

EXAM = "ssc-cgl"  # any library exam works; this one is used for the add/list flow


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


def add(client, auth, catalog_id=EXAM, **body):
    return client.post(f"/api/catalog/exams/{catalog_id}/add", json=body, headers=auth)


# ---------- the library files ----------
def test_library_has_the_top_ten_exams():
    catalog = get_catalog()
    assert len(catalog) >= 10
    for exam in catalog.values():
        assert exam.topic_count > 0
        assert exam.official_url.startswith("https://")


def test_every_subject_fits_the_user_limits():
    for exam in get_catalog().values():
        assert len(exam.subjects) <= syllabus_routes.MAX_SUBJECTS_PER_EXAM
        for s in exam.subjects:
            assert len(s.topics) <= syllabus_routes.MAX_TOPICS_PER_SUBJECT


def test_every_exam_has_books_at_every_level():
    for exam in get_catalog().values():
        assert {b.level for b in exam.books} == {"beginner", "intermediate", "experienced"}, exam.id


# Government publishers only. Update #23 added IGNOU's eGyanKosh (a central university), NPTEL (IITs, Ministry of
# Education) and CBSE's academic site, for reasoning, English and computer topics that NCERT doesn't cover.
OFFICIAL_SITES = (
    "ncert.nic.in", "nios.ac.in", "upsc.gov.in", "indiabudget.gov.in", "rbi.org.in", "prsindia.org", "pib.gov.in",
    "egyankosh.ac.in", "nptel.ac.in", "cbseacademic.nic.in",
)


def _host(url):
    return url.split("/")[2].removeprefix("www.")


def test_free_links_are_official_sites_only():
    # Free links must be legal copies: government / official sites only, never random PDF hosts.
    for exam in get_catalog().values():
        for b in exam.books:
            if b.url:
                assert _host(b.url) in OFFICIAL_SITES, f"{exam.id}: {b.title} links to {b.url}"
        for s in exam.subjects:
            for m in s.materials:
                assert _host(m.url) in OFFICIAL_SITES, f"{exam.id}: {m.title} links to {m.url}"


def test_every_exam_has_topic_study_material():
    for exam in get_catalog().values():
        topics_with_links = {(s.name, m.topic) for s in exam.subjects for m in s.materials}
        assert len(topics_with_links) >= 15, exam.id


def test_reasoning_english_and_computer_topics_have_study_links():
    """Update #23: these subjects had no links before. English and computer subjects are well covered;
    reasoning only partly (little official material exists for it). At most 3 links per topic."""
    for exam in get_catalog().values():
        for s in exam.subjects:
            name = s.name.lower()
            is_english_or_computer = "computer" in name or name.startswith(("english", "gat: english"))
            if not (is_english_or_computer or "reasoning" in name):
                continue
            per_topic = {}
            for m in s.materials:
                per_topic[m.topic] = per_topic.get(m.topic, 0) + 1
            label = f"{exam.id} / {s.name}: {len(per_topic)}/{len(s.topics)} topics"
            assert len(per_topic) >= (len(s.topics) * 0.8 if is_english_or_computer else 3), label
            assert max(per_topic.values()) <= 3, label


def _write(tmp_path, name, data):
    (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")


def _valid(**changes):
    exam = {
        "id": "demo",
        "name": "Demo Exam",
        "short_name": "Demo",
        "category": "ssc",
        "conducting_body": "Demo Commission",
        "description": "A demo.",
        "eligibility": "Anyone.",
        "official_url": "https://example.gov.in",
        "last_verified": "2026-12-11",
        "version": 1,
        "stages": [{"name": "Only stage"}],
        "subjects": [{"name": "Maths", "topics": ["Algebra"]}],
    }
    exam.update(changes)
    return exam


def test_a_valid_file_loads(tmp_path):
    _write(tmp_path, "demo.json", _valid())
    assert list(load_catalog(tmp_path)) == ["demo"]


@pytest.mark.parametrize(
    "file_name, data, message",
    [
        ("demo.json", _valid(id="other"), "must be"),  # id must match the file name
        ("demo.json", _valid(official_url="http://x.in"), "https://"),
        ("demo.json", _valid(last_verified="11-12-2026"), "last_verified"),
        ("demo.json", _valid(category="state"), "category"),
        ("demo.json", _valid(subjects=[{"name": "M", "topics": ["A", "a"]}]), "listed twice"),
        ("demo.json", _valid(subjects=[{"name": "M", "topics": ["A"]}, {"name": "m", "topics": ["B"]}]), "listed twice"),
        ("demo.json", _valid(subjects=[{"name": "M", "topics": []}]), "topics"),
        ("demo.json", _valid(books=[{"title": "B", "author": "A", "level": "beginner", "subject": "Physics", "why": "x"}]), "not one of"),
        ("demo.json", _valid(books=[{"title": "B", "author": "A", "level": "expert", "why": "x"}]), "level"),
        ("demo.json", _valid(books=[{"title": "B", "author": "A", "level": "beginner", "why": "x", "url": "http://x.in"}]), "https://"),
        ("demo.json", _valid(books=[{"title": "B", "author": "A", "level": "beginner", "why": "x"}] * 2), "listed twice"),
        ("demo.json", _valid(subjects=[{"name": "M", "topics": ["A"], "materials": [{"topic": "Z", "title": "T", "url": "https://ncert.nic.in/x.pdf"}]}]), "not in subject"),
        ("demo.json", _valid(subjects=[{"name": "M", "topics": ["A"], "materials": [{"topic": "A", "title": "T", "url": "http://ncert.nic.in/x.pdf"}]}]), "https://"),
    ],
)
def test_a_broken_file_is_refused_with_its_name(tmp_path, file_name, data, message):
    _write(tmp_path, file_name, data)
    with pytest.raises(CatalogError) as exc:
        load_catalog(tmp_path)
    assert file_name in str(exc.value) and message in str(exc.value)


def test_bad_json_is_refused(tmp_path):
    (tmp_path / "demo.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(CatalogError, match="demo.json"):
        load_catalog(tmp_path)


# ---------- the API ----------
def test_library_needs_login(client):
    assert client.get("/api/catalog/exams").status_code == 401
    assert client.get(f"/api/catalog/exams/{EXAM}").status_code == 401
    assert client.post(f"/api/catalog/exams/{EXAM}/add", json={}).status_code == 401


def test_list_and_detail(client, auth):
    items = client.get("/api/catalog/exams", headers=auth).json()
    assert len(items) == len(get_catalog())
    cgl = next(i for i in items if i["id"] == EXAM)
    assert cgl["category_label"] == "SSC" and cgl["added_exam_id"] is None
    assert "subjects" not in cgl  # the list stays small

    detail = client.get(f"/api/catalog/exams/{EXAM}", headers=auth).json()
    assert detail["topic_count"] == sum(len(s["topics"]) for s in detail["subjects"])
    assert detail["stages"] and detail["official_url"].startswith("https://")
    assert detail["books"] and {"title", "author", "level", "why"} <= set(detail["books"][0])
    material = next(m for s in detail["subjects"] for m in s["materials"])
    assert set(material) == {"topic", "title", "url"}


def test_unknown_exam_is_404(client, auth):
    assert client.get("/api/catalog/exams/nope", headers=auth).status_code == 404
    assert add(client, auth, "nope").status_code == 404


def test_add_copies_every_subject_and_topic(client, auth):
    source = get_catalog()[EXAM]
    r = add(client, auth, name="CGL 2027", exam_date="2027-06-01")
    assert r.status_code == 201
    mine = r.json()
    assert mine["name"] == "CGL 2027" and mine["exam_date"] == "2027-06-01"
    assert mine["catalog_id"] == EXAM
    assert mine["progress"] == {"total": source.topic_count, "done": 0, "percent": 0}

    subjects = client.get(f"/api/exams/{mine['id']}/subjects", headers=auth).json()
    assert [s["name"] for s in subjects] == [s.name for s in source.subjects]
    topics = client.get(f"/api/subjects/{subjects[0]['id']}/topics", headers=auth).json()
    assert [t["name"] for t in topics] == source.subjects[0].topics
    assert all(t["status"] == "not_started" for t in topics)

    # The exam list shows it as a normal exam with its library link, and the library marks it as added.
    exams = client.get("/api/exams", headers=auth).json()
    assert exams[0]["catalog_id"] == EXAM and exams[0]["progress"]["total"] == source.topic_count
    items = client.get("/api/catalog/exams", headers=auth).json()
    assert next(i for i in items if i["id"] == EXAM)["added_exam_id"] == mine["id"]


def test_default_name_is_the_short_name(client, auth):
    assert add(client, auth).json()["name"] == get_catalog()[EXAM].short_name


def test_added_topics_work_like_hand_made_ones(client, auth):
    mine = add(client, auth).json()
    subject = client.get(f"/api/exams/{mine['id']}/subjects", headers=auth).json()[0]
    topic = client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json()[0]
    r = client.patch(f"/api/topics/{topic['id']}", json={"status": "done", "today": "2026-12-11"}, headers=auth)
    assert r.status_code == 200 and r.json()["next_revision_at"] == "2026-12-12"
    assert client.get("/api/exams", headers=auth).json()[0]["progress"]["done"] == 1


def test_bad_body_is_refused(client, auth):
    assert add(client, auth, exam_date="tomorrow").status_code == 422
    assert add(client, auth, name="   ").status_code == 422


def test_exam_limit(client, auth, monkeypatch):
    monkeypatch.setattr("app.routes.catalog.MAX_EXAMS_PER_USER", 1)
    assert add(client, auth).status_code == 201
    r = add(client, auth)
    assert r.status_code == 400 and "at most 1" in r.json()["detail"]


def test_users_only_see_their_own_added_exams(client, auth):
    mine = add(client, auth).json()
    other = make_user(client, "Sita", "sita@test.com")
    items = client.get("/api/catalog/exams", headers=other).json()
    assert all(i["added_exam_id"] is None for i in items)
    assert client.get("/api/exams", headers=other).json() == []
    assert client.get(f"/api/exams/{mine['id']}/subjects", headers=other).status_code == 404


# ---------- saving recommended books (never twice) ----------
def save_book(client, auth, catalog_id, title, subject_id=None):
    return client.post(f"/api/catalog/exams/{catalog_id}/books/save", json={"title": title, "subject_id": subject_id}, headers=auth)


def my_resources(client, auth):
    return client.get("/api/resources", params={"limit": 50}, headers=auth).json()["items"]


def test_saving_a_book_twice_stores_it_once(client, auth):
    book = get_catalog()[EXAM].books[0]
    first = save_book(client, auth, EXAM, book.title)
    assert first.status_code == 200 and first.json()["created"] is True
    second = save_book(client, auth, EXAM, book.title).json()
    assert second == {"resource_id": first.json()["resource_id"], "created": False}
    items = my_resources(client, auth)
    assert len(items) == 1 and items[0]["type"] == "book" and items[0]["url"] == book.url


def test_same_book_from_two_exams_is_one_resource_with_both_tags(client, auth):
    lucent = "Lucent's General Knowledge"
    assert save_book(client, auth, "ssc-cgl", lucent).json()["created"] is True
    assert save_book(client, auth, "rrb-ntpc", lucent).json()["created"] is False
    items = my_resources(client, auth)
    assert len(items) == 1
    assert {"ssc cgl", "rrb ntpc"} <= set(items[0]["tags"])


def test_detail_marks_saved_books(client, auth):
    book = get_catalog()[EXAM].books[0]
    save_book(client, auth, EXAM, book.title)
    books = client.get(f"/api/catalog/exams/{EXAM}", headers=auth).json()["books"]
    assert [b["title"] for b in books if b["saved"]] == [book.title]
    # Deleting the resource makes the book saveable again.
    rid = my_resources(client, auth)[0]["id"]
    client.delete(f"/api/resources/{rid}", headers=auth)
    assert not any(b["saved"] for b in client.get(f"/api/catalog/exams/{EXAM}", headers=auth).json()["books"])
    assert save_book(client, auth, EXAM, book.title).json()["created"] is True


def test_saved_book_links_to_your_subject_only(client, auth):
    mine = add(client, auth).json()
    subject = client.get(f"/api/exams/{mine['id']}/subjects", headers=auth).json()[0]
    book = next(b for b in get_catalog()[EXAM].books if b.subject == subject["name"])
    assert save_book(client, auth, EXAM, book.title, subject["id"]).status_code == 200
    assert my_resources(client, auth)[0]["subject_id"] == subject["id"]
    # Someone else's subject id is refused.
    other = make_user(client, "Sita", "sita@test.com")
    assert save_book(client, other, EXAM, book.title, subject["id"]).status_code == 404


def test_unknown_book_is_404_and_users_are_separate(client, auth):
    assert save_book(client, auth, EXAM, "No such book").status_code == 404
    book = get_catalog()[EXAM].books[0]
    save_book(client, auth, EXAM, book.title)
    other = make_user(client, "Sita", "sita@test.com")
    assert not any(b["saved"] for b in client.get(f"/api/catalog/exams/{EXAM}", headers=other).json()["books"])
    assert save_book(client, other, EXAM, book.title).json()["created"] is True  # their own copy


def test_database_refuses_a_duplicate_book(client, auth):
    # The unique index is the last line of defence (two clicks at the same moment).
    import asyncio
    from pymongo.errors import DuplicateKeyError
    from app.core.database import get_db

    book = get_catalog()[EXAM].books[0]
    save_book(client, auth, EXAM, book.title)
    doc = asyncio.run(get_db().resources.find_one({"book_key": book.key}))
    doc.pop("_id")
    with pytest.raises(DuplicateKeyError):
        asyncio.run(get_db().resources.insert_one(doc))
