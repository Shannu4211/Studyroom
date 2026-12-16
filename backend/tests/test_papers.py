"""Update #24: past papers inside Mock Tests and PYQs (official links only). Run with:  pytest -q"""
import copy

import pytest
from fastapi.testclient import TestClient

from app.core import papers as papers_core
from app.core import priority as priority_module
from app.core.catalog import CatalogExam
from app.main import app
from app.routes import catalog as catalog_routes
from app.routes import papers as papers_routes
from app.schemas import syllabus as syllabus_schemas

P23 = "https://upsc.gov.in/uploads/2023/prelims-gs1.pdf"
P24 = "https://upsc.gov.in/uploads/2024/prelims-gs1.pdf"
P24_CSAT = "https://upsc.gov.in/uploads/2024/prelims-csat.pdf"
OTHER = "https://upsc.gov.in/uploads/2024/cds-english.pdf"

DEMO = {
    "id": "demo",
    "name": "Demo Exam",
    "short_name": "Demo",
    "category": "civil_services",
    "conducting_body": "Demo Commission",
    "description": "A demo.",
    "eligibility": "Anyone.",
    "official_url": "https://example.gov.in",
    "last_verified": "2026-12-12",
    "version": 1,
    "stages": [
        {
            "name": "Prelims",
            "papers": [
                {"name": "GS I", "questions": 100, "marks": 200, "duration_min": 120},
                {"name": "CSAT", "questions": 80, "marks": 200, "duration_min": 120},
            ],
        }
    ],
    "subjects": [{"name": "Polity", "topics": ["Constitution"]}],
    "past_papers": [
        {"year": 2023, "stage": "Prelims", "paper": "GS I", "title": "Prelims 2023: GS I", "url": P23},
        {"year": 2024, "stage": "Prelims", "paper": "GS I", "title": "Prelims 2024: GS I", "url": P24},
        {"year": 2024, "stage": "Prelims", "paper": "CSAT", "title": "Prelims 2024: CSAT", "url": P24_CSAT},
    ],
}


def _other():
    data = copy.deepcopy(DEMO)
    data.update(id="other", name="Other Exam", short_name="Other")
    data["past_papers"] = [
        {"year": 2024, "stage": "Prelims", "paper": "GS I", "title": "Other 2024: English", "url": OTHER}
    ]
    return data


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


@pytest.fixture
def library(monkeypatch):
    lib = {"demo": CatalogExam.model_validate(DEMO), "other": CatalogExam.model_validate(_other())}
    for module in (catalog_routes, papers_core, papers_routes, priority_module, syllabus_schemas):
        monkeypatch.setattr(module, "get_catalog", lambda: lib)
    return lib


def add_exam(client, auth, catalog_id="demo", **body):
    r = client.post(f"/api/catalog/exams/{catalog_id}/add", json=body, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def test_body(exam_id=None, **changes):
    body = {
        "name": "Mock", "date": "2027-03-10", "total_marks": 200, "scored_marks": 110,
        "attempted": 80, "correct": 60, "wrong": 20,
    }
    if exam_id:
        body["exam_id"] = exam_id
    return {**body, **changes}


def log_test(client, auth, exam_id, paper_url, **changes):
    r = client.post("/api/mock-tests", json=test_body(exam_id, paper_url=paper_url, **changes), headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def papers_of(client, auth, exam_id):
    r = client.get(f"/api/exams/{exam_id}/papers", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- mock tests remember their paper ----------
def test_a_test_can_come_from_an_official_paper(client, auth, library):
    exam = add_exam(client, auth)
    test = log_test(client, auth, exam["id"], P24)
    assert test["paper_url"] == P24 and test["paper_title"] == "Prelims 2024: GS I"
    listed = client.get("/api/mock-tests", headers=auth).json()["items"][0]
    assert listed["paper_title"] == "Prelims 2024: GS I"


def test_only_official_library_papers_are_accepted(client, auth, library):
    exam = add_exam(client, auth)
    for url in ("https://adda247.com/some-paper.pdf", "http://upsc.gov.in/x.pdf", "javascript:alert(1)"):
        r = client.post("/api/mock-tests", json=test_body(exam["id"], paper_url=url), headers=auth)
        assert r.status_code == 422, url
        assert "official past paper" in r.json()["detail"]
    assert client.get("/api/mock-tests", headers=auth).json()["total"] == 0


def test_a_paper_must_belong_to_the_exam_it_is_logged_for(client, auth, library):
    demo, other = add_exam(client, auth, "demo"), add_exam(client, auth, "other")
    r = client.post("/api/mock-tests", json=test_body(demo["id"], paper_url=OTHER), headers=auth)
    assert r.status_code == 422 and "belongs to Other" in r.json()["detail"]
    log_test(client, auth, other["id"], OTHER)  # the right exam is fine
    # A hand-made exam, or no exam at all, can still log an official paper.
    mine = client.post("/api/exams", json={"name": "My own"}, headers=auth).json()
    log_test(client, auth, mine["id"], P23)
    log_test(client, auth, None, P23)


def test_changing_the_paper_or_exam_of_a_test_is_checked_too(client, auth, library):
    demo, other = add_exam(client, auth, "demo"), add_exam(client, auth, "other")
    test = log_test(client, auth, demo["id"], P24)
    patch = lambda body: client.patch(f"/api/mock-tests/{test['id']}", json=body, headers=auth)  # noqa: E731
    assert patch({"paper_url": OTHER}).status_code == 422  # not this exam's paper
    assert patch({"exam_id": other["id"]}).status_code == 422  # the paper would no longer match its exam
    assert patch({"name": "Renamed"}).json()["paper_url"] == P24  # other edits keep the link
    assert patch({"paper_url": P23}).json()["paper_title"] == "Prelims 2023: GS I"
    cleared = patch({"paper_url": None}).json()
    assert cleared["paper_url"] is None and cleared["paper_title"] is None


# ---------- PYQs ----------
def pyq(client, auth, **body):
    return client.post("/api/pyqs", json={"year": 2024, **body}, headers=auth)


def test_a_pyq_needs_its_text_or_its_number(client, auth, library):
    assert pyq(client, auth).status_code == 422
    assert pyq(client, auth, question="  ", question_no=" ").status_code == 422
    by_number = pyq(client, auth, question_no=" 57 ", paper_url=P24)
    assert by_number.status_code == 201, by_number.text
    body = by_number.json()
    assert (body["question"], body["question_no"], body["paper_title"]) == ("", "57", "Prelims 2024: GS I")
    assert pyq(client, auth, question="What is the Preamble?").status_code == 201  # the old way still works


def test_pyq_paper_links_are_official_only(client, auth, library):
    assert pyq(client, auth, question_no="1", paper_url="https://adda247.com/x.pdf").status_code == 422
    assert pyq(client, auth, question_no="1", paper_url=P23).status_code == 201


def test_editing_a_pyq_keeps_it_valid(client, auth, library):
    made = pyq(client, auth, question_no="5", paper_url=P24).json()
    url = f"/api/pyqs/{made['id']}"
    assert client.patch(url, json={"question_no": ""}, headers=auth).status_code == 422  # nothing left to identify it
    assert client.patch(url, json={"paper_url": "https://adda247.com/x.pdf"}, headers=auth).status_code == 422
    assert client.patch(url, json={"question": "Now with text", "question_no": ""}, headers=auth).status_code == 200
    cleared = client.patch(url, json={"paper_url": None}, headers=auth).json()
    assert cleared["paper_url"] is None and cleared["question"] == "Now with text"


def test_pyqs_can_be_searched_by_question_number(client, auth, library):
    pyq(client, auth, question_no="57", paper="Prelims")
    pyq(client, auth, question="Federalism", paper="Prelims")
    found = client.get("/api/pyqs", params={"q": "57"}, headers=auth).json()
    assert [p["question_no"] for p in found["items"]] == ["57"]


# ---------- one exam's papers ----------
def test_papers_of_an_exam_newest_first_with_marks(client, auth, library):
    exam = add_exam(client, auth)
    got = papers_of(client, auth, exam["id"])
    assert (got["catalog_id"], got["conducting_body"], got["official_url"]) == ("demo", "Demo Commission", "https://example.gov.in")
    assert [p["title"] for p in got["papers"]] == ["Prelims 2024: GS I", "Prelims 2024: CSAT", "Prelims 2023: GS I"]
    first = got["papers"][0]
    assert (first["total_marks"], first["total_questions"], first["attempts"], first["latest"], first["pyq_count"]) == (200, 100, 0, None, 0)


def test_your_attempts_and_noted_questions_show_on_each_paper(client, auth, library):
    exam = add_exam(client, auth)
    log_test(client, auth, exam["id"], P24, date="2027-03-01", scored_marks=100)
    newest = log_test(client, auth, exam["id"], P24, date="2027-03-20", scored_marks=150)
    log_test(client, auth, exam["id"], P24, date="2027-03-10", scored_marks=120)  # logged later, but an older date
    for n in ("1", "2", "3"):
        pyq(client, auth, question_no=n, paper_url=P24)
    pyq(client, auth, question_no="9", paper_url=P23)
    by_url = {p["url"]: p for p in papers_of(client, auth, exam["id"])["papers"]}
    gs24 = by_url[P24]
    assert gs24["attempts"] == 3 and gs24["pyq_count"] == 3
    assert gs24["latest"] == {"test_id": newest["id"], "date": "2027-03-20", "scored_marks": 150, "total_marks": 200, "score_percent": 75.0}
    assert (by_url[P23]["attempts"], by_url[P23]["pyq_count"]) == (0, 1)
    assert by_url[P24_CSAT]["latest"] is None


def test_attempts_are_counted_per_exam(client, auth, library):
    this_year, next_year = add_exam(client, auth, name="This year"), add_exam(client, auth, name="Next year")
    log_test(client, auth, this_year["id"], P24)
    assert papers_of(client, auth, this_year["id"])["papers"][0]["attempts"] == 1
    assert papers_of(client, auth, next_year["id"])["papers"][0]["attempts"] == 0


def test_hand_made_exams_have_no_papers(client, auth, library):
    mine = client.post("/api/exams", json={"name": "My own"}, headers=auth).json()
    got = papers_of(client, auth, mine["id"])
    assert (got["papers"], got["catalog_id"], got["official_url"]) == ([], None, None)


def test_papers_are_private(client, auth, library):
    exam = add_exam(client, auth)
    log_test(client, auth, exam["id"], P24)
    other = make_user(client, "Sita", "sita@test.com")
    assert client.get(f"/api/exams/{exam['id']}/papers", headers=other).status_code == 404
    assert client.get(f"/api/exams/{exam['id']}/papers").status_code == 401
    assert client.get("/api/mock-tests/exams").status_code == 401
    assert client.get("/api/mock-tests/exams", headers=other).json() == {"exams": [], "other_tests": 0}


# ---------- the Mock Tests landing page ----------
def test_exam_cards_for_the_mock_tests_page(client, auth, library):
    demo = add_exam(client, auth, "demo", exam_date="2099-05-01")
    other = add_exam(client, auth, "other", exam_date="2099-02-01")
    mine = client.post("/api/exams", json={"name": "My own"}, headers=auth).json()
    log_test(client, auth, demo["id"], P24, date="2027-03-01", scored_marks=100)
    log_test(client, auth, demo["id"], None, date="2027-03-05", scored_marks=150)
    log_test(client, auth, None, None, date="2027-03-06")  # not linked to any exam

    got = client.get("/api/mock-tests/exams", headers=auth).json()
    assert got["other_tests"] == 1
    assert [c["name"] for c in got["exams"]] == ["Other", "Demo", "My own"]  # nearest exam first
    cards = {c["exam_id"]: c for c in got["exams"]}
    assert (cards[demo["id"]]["paper_count"], cards[demo["id"]]["tests"]) == (3, 2)
    assert (cards[demo["id"]]["last_score_percent"], cards[demo["id"]]["last_test_date"]) == (75.0, "2027-03-05")
    assert (cards[other["id"]]["paper_count"], cards[other["id"]]["tests"], cards[other["id"]]["last_score_percent"]) == (1, 0, None)
    assert (cards[mine["id"]]["paper_count"], cards[mine["id"]]["catalog_id"]) == (0, None)


def test_real_library_papers_can_be_logged(client, auth):
    """With the real library: pick a real exam that has papers and log one of them."""
    from app.core.catalog import get_catalog

    exam = next(e for e in get_catalog().values() if e.past_papers)
    mine = client.post(f"/api/catalog/exams/{exam.id}/add", json={}, headers=auth).json()
    paper = exam.past_papers[0]
    log_test(client, auth, mine["id"], paper.url)
    first = next(p for p in papers_of(client, auth, mine["id"])["papers"] if p["url"] == paper.url)
    assert first["attempts"] == 1
