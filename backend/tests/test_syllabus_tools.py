"""Update #5: duplicate an exam, import topics from text, copy a syllabus as text. Run with:  pytest -q"""
import pytest
from fastapi.testclient import TestClient

from app.core.syllabus_import import OutlineError, build_outline, parse_outline
from app.main import app
from app.routes import syllabus as syllabus_routes

FAKE_ID = "64b000000000000000000000"

SAMPLE = """
# Polity
Preamble
- Fundamental Rights
* DPSP

# History
1. Harappan civilisation
2) Vedic age
"""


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
    return client.post("/api/exams", json={"name": name, "exam_date": "2027-05-26"}, headers=auth).json()


def import_text(client, auth, exam_id, text, preview=False):
    return client.post(f"/api/exams/{exam_id}/import", json={"text": text, "preview": preview}, headers=auth)


def tree(client, auth, exam_id):
    """{subject name: [topic names]} in their order."""
    out = {}
    for s in client.get(f"/api/exams/{exam_id}/subjects", headers=auth).json():
        out[s["name"]] = [t["name"] for t in client.get(f"/api/subjects/{s['id']}/topics", headers=auth).json()]
    return out


# ---------- the text format ----------
def test_parser_reads_subjects_topics_and_bullets():
    parsed = parse_outline(SAMPLE)
    assert [(p.name, p.topics) for p in parsed] == [
        ("Polity", ["Preamble", "Fundamental Rights", "DPSP"]),
        ("History", ["Harappan civilisation", "Vedic age"]),
    ]


def test_parser_merges_repeated_subjects_and_skips_repeated_topics():
    parsed = parse_outline("# Polity\nPreamble\n# polity\npreamble\nRights")
    assert [(p.name, p.topics) for p in parsed] == [("Polity", ["Preamble", "Rights"])]


@pytest.mark.parametrize(
    "text, message",
    [
        ("Preamble\n# Polity", "Line 1"),  # a topic before any subject
        ("#\nPreamble", "name after the #"),
        ("   \n\n", "Nothing to import"),
        ("# " + "x" * 201, "at most 200"),
        ("# Polity\n" + "y" * 201, "at most 200"),
    ],
)
def test_parser_explains_problems(text, message):
    with pytest.raises(OutlineError, match=message):
        parse_outline(text)


def test_outline_text_round_trips():
    text = build_outline([("Polity", ["Preamble", "Rights"]), ("History", [])])
    assert text == "# Polity\nPreamble\nRights\n\n# History\n"
    assert [(p.name, p.topics) for p in parse_outline(text)] == [("Polity", ["Preamble", "Rights"]), ("History", [])]


# ---------- import ----------
def test_import_creates_subjects_and_topics(client, auth):
    exam = add_exam(client, auth)
    r = import_text(client, auth, exam["id"], SAMPLE)
    assert r.status_code == 200
    assert r.json() == {"preview": False, "subjects_created": 2, "subjects_reused": 0, "topics_created": 5, "topics_skipped": 0}
    assert tree(client, auth, exam["id"]) == {
        "Polity": ["Preamble", "Fundamental Rights", "DPSP"],
        "History": ["Harappan civilisation", "Vedic age"],
    }
    # new topics start fresh, like topics added by hand
    subject = client.get(f"/api/exams/{exam['id']}/subjects", headers=auth).json()[0]
    topic = client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json()[0]
    assert topic["status"] == "not_started" and topic["next_revision_at"] is None and topic["notes_count"] == 0


def test_import_adds_to_existing_subjects_and_twice_adds_nothing(client, auth):
    exam = add_exam(client, auth)
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth)

    r = import_text(client, auth, exam["id"], SAMPLE).json()
    assert (r["subjects_created"], r["subjects_reused"], r["topics_created"], r["topics_skipped"]) == (1, 1, 4, 1)
    assert tree(client, auth, exam["id"])["Polity"] == ["Preamble", "Fundamental Rights", "DPSP"]  # appended in order

    again = import_text(client, auth, exam["id"], SAMPLE).json()
    assert (again["subjects_created"], again["topics_created"], again["topics_skipped"]) == (0, 0, 5)


def test_import_preview_changes_nothing(client, auth):
    exam = add_exam(client, auth)
    r = import_text(client, auth, exam["id"], SAMPLE, preview=True).json()
    assert r["preview"] is True and r["topics_created"] == 5
    assert tree(client, auth, exam["id"]) == {}


def test_import_errors(client, auth, monkeypatch):
    exam = add_exam(client, auth)
    r = import_text(client, auth, exam["id"], "Preamble")
    assert r.status_code == 422 and "Line 1" in r.json()["detail"]
    assert client.post(f"/api/exams/{exam['id']}/import", json={"text": ""}, headers=auth).status_code == 422
    assert client.post(f"/api/exams/{exam['id']}/import", json={"text": "# A\n" + "x\n" * 30_000}, headers=auth).status_code == 422

    # limits are checked BEFORE anything is written
    monkeypatch.setattr("app.routes.syllabus_tools.MAX_TOPICS_PER_SUBJECT", 3)
    r = import_text(client, auth, exam["id"], "# Small\na\nb\n# Big\n1\n2\n3\n4")
    assert r.status_code == 400 and '"Big"' in r.json()["detail"]
    assert tree(client, auth, exam["id"]) == {}  # not even "Small" was created
    monkeypatch.setattr("app.routes.syllabus_tools.MAX_SUBJECTS_PER_EXAM", 1)
    assert import_text(client, auth, exam["id"], "# A\nx\n# B\ny").status_code == 400


# ---------- duplicate ----------
def test_duplicate_copies_structure_but_not_progress(client, auth):
    exam = add_exam(client, auth)
    import_text(client, auth, exam["id"], SAMPLE)
    subject = client.get(f"/api/exams/{exam['id']}/subjects", headers=auth).json()[0]
    first = client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json()[0]
    client.patch(f"/api/topics/{first['id']}", json={"status": "done", "today": "2027-03-10"}, headers=auth)

    r = client.post(f"/api/exams/{exam['id']}/duplicate", json={}, headers=auth)
    assert r.status_code == 201
    copy = r.json()
    assert copy["name"] == "UPSC (copy)" and copy["exam_date"] == "2027-05-26"
    assert copy["progress"] == {"total": 5, "done": 0, "percent": 0}
    assert tree(client, auth, copy["id"]) == tree(client, auth, exam["id"])
    copied_subject = client.get(f"/api/exams/{copy['id']}/subjects", headers=auth).json()[0]
    copied_topic = client.get(f"/api/subjects/{copied_subject['id']}/topics", headers=auth).json()[0]
    assert copied_topic["status"] == "not_started" and copied_topic["next_revision_at"] is None
    # the original keeps its progress
    assert client.get(f"/api/subjects/{subject['id']}/topics", headers=auth).json()[0]["status"] == "done"

    named = client.post(f"/api/exams/{exam['id']}/duplicate", json={"name": "UPSC 2028"}, headers=auth).json()
    assert named["name"] == "UPSC 2028"


def test_duplicate_respects_the_exam_limit(client, auth, monkeypatch):
    exam = add_exam(client, auth)
    monkeypatch.setattr("app.routes.syllabus_tools.MAX_EXAMS_PER_USER", 1)
    r = client.post(f"/api/exams/{exam['id']}/duplicate", json={}, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]
    assert syllabus_routes.MAX_EXAMS_PER_USER == 20  # the real limit is untouched


# ---------- outline (copy as text) ----------
def test_outline_gives_text_that_imports_back(client, auth):
    exam = add_exam(client, auth)
    import_text(client, auth, exam["id"], SAMPLE)
    text = client.get(f"/api/exams/{exam['id']}/outline", headers=auth).json()["text"]
    assert text.startswith("# Polity\nPreamble\n")
    other = add_exam(client, auth, "For a friend")
    import_text(client, auth, other["id"], text)
    assert tree(client, auth, other["id"]) == tree(client, auth, exam["id"])


# ---------- ids and isolation ----------
@pytest.mark.parametrize("bad_id", ["nope", FAKE_ID])
def test_bad_exam_ids(client, auth, bad_id):
    assert client.post(f"/api/exams/{bad_id}/duplicate", json={}, headers=auth).status_code == 404
    assert client.get(f"/api/exams/{bad_id}/outline", headers=auth).status_code == 404
    assert import_text(client, auth, bad_id, SAMPLE).status_code == 404


def test_users_cannot_copy_read_or_import_into_each_others_exams(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    exam = add_exam(client, a)
    import_text(client, a, exam["id"], SAMPLE)
    assert client.post(f"/api/exams/{exam['id']}/duplicate", json={}, headers=b).status_code == 404
    assert client.get(f"/api/exams/{exam['id']}/outline", headers=b).status_code == 404
    assert import_text(client, b, exam["id"], "# Hack\nx").status_code == 404
    assert client.get("/api/exams", headers=b).json() == []
    assert "Hack" not in tree(client, a, exam["id"])
