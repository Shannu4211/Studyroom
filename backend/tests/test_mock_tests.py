"""Mock test tracker tests. Run with:  pytest -q"""
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes import mock_tests as mock_routes

FAKE_ID = "64b000000000000000000000"
URL = "/api/mock-tests"

# A UPSC-style prelims test: 100 questions, 2 marks each, -0.66 for a wrong answer.
BASE = {
    "name": "Test 1",
    "date": "2027-03-10",
    "total_marks": 200,
    "scored_marks": 110.6,
    "total_questions": 100,
    "attempted": 80,
    "correct": 60,
    "wrong": 20,
}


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


def add(client, auth, **changes):
    time.sleep(0.005)  # keeps the order of tests on the same day predictable
    r = client.post(URL, json={**BASE, **changes}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def post_status(client, auth, **changes):
    return client.post(URL, json={**BASE, **changes}, headers=auth).status_code


def summary(client, auth, **params):
    r = client.get(f"{URL}/summary", params=params, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def add_syllabus(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    polity = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    economy = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Economy"}, headers=auth).json()
    return exam, polity, economy


# ---------- auth required ----------
def test_all_routes_need_login(client):
    assert client.get(URL).status_code == 401
    assert client.get(f"{URL}/summary").status_code == 401
    assert client.post(URL, json=BASE).status_code == 401
    assert client.patch(f"{URL}/{FAKE_ID}", json={"name": "x"}).status_code == 401
    assert client.delete(f"{URL}/{FAKE_ID}").status_code == 401


# ---------- CRUD and calculated numbers ----------
def test_mock_test_crud_and_percentages(client, auth):
    exam, polity, _ = add_syllabus(client, auth)
    t = add(client, auth, exam_id=exam["id"], time_taken_min=115, weak_subject_ids=[polity["id"], polity["id"]], notes=" Revise Polity ")
    assert t["score_percent"] == 55.3  # 110.6 / 200
    assert t["accuracy_percent"] == 75.0  # 60 / 80
    assert t["unattempted"] == 20
    assert t["exam_name"] == "UPSC" and t["time_taken_min"] == 115
    assert t["weak_subjects"] == [{"id": polity["id"], "name": "Polity"}]  # duplicates dropped
    assert t["notes"] == "Revise Polity"

    u = client.patch(f"{URL}/{t['id']}", json={"scored_marks": 120, "time_taken_min": None, "exam_id": None}, headers=auth)
    assert u.status_code == 200
    assert u.json()["score_percent"] == 60.0 and u.json()["time_taken_min"] is None and u.json()["exam_id"] is None
    assert u.json()["name"] == "Test 1"  # untouched

    assert client.delete(f"{URL}/{t['id']}", headers=auth).status_code == 204
    assert client.get(URL, headers=auth).json() == {"items": [], "total": 0}
    assert client.delete(f"{URL}/{t['id']}", headers=auth).status_code == 404


def test_optional_fields_and_nothing_attempted(client, auth):
    t = add(client, auth, total_questions=None, attempted=0, correct=0, wrong=0, scored_marks=0)
    assert t["accuracy_percent"] is None  # no divide-by-zero
    assert t["unattempted"] is None and t["total_questions"] is None
    assert t["weak_subjects"] == [] and t["notes"] == ""


def test_negative_scores_are_allowed(client, auth):
    t = add(client, auth, scored_marks=-6.6, attempted=10, correct=0, wrong=10)
    assert t["score_percent"] == -3.3


# ---------- validation ----------
def test_validation(client, auth):
    assert post_status(client, auth, name="  ") == 422
    assert post_status(client, auth, date="10-03-2027") == 422
    assert post_status(client, auth, total_marks=0) == 422
    assert post_status(client, auth, scored_marks=201) == 422  # more than total
    assert post_status(client, auth, scored_marks=-201) == 422  # below minus total
    assert post_status(client, auth, correct=70, wrong=20) == 422  # 90 > attempted 80
    assert post_status(client, auth, attempted=101, correct=60, wrong=20) == 422  # more than total questions
    assert post_status(client, auth, attempted=-1) == 422
    assert post_status(client, auth, time_taken_min=0) == 422
    assert post_status(client, auth, notes="n" * 2001) == 422
    assert post_status(client, auth, weak_subject_ids=[FAKE_ID] * 1 + [f"{i:024x}" for i in range(10)]) == 422  # 11 subjects
    assert post_status(client, auth, correct=50, wrong=20) == 201  # 70 <= 80 is fine (some not checked)


def test_edits_must_keep_the_numbers_consistent(client, auth):
    t = add(client, auth)
    assert client.patch(f"{URL}/{t['id']}", json={"scored_marks": 250}, headers=auth).status_code == 422
    assert client.patch(f"{URL}/{t['id']}", json={"attempted": 50}, headers=auth).status_code == 422  # correct+wrong = 80
    assert client.patch(f"{URL}/{t['id']}", json={"total_questions": 70}, headers=auth).status_code == 422  # attempted 80
    r = client.patch(f"{URL}/{t['id']}", json={"total_questions": None}, headers=auth)  # clearing it is fine
    assert r.status_code == 200 and r.json()["unattempted"] is None
    r = client.patch(f"{URL}/{t['id']}", json={"total_marks": 100, "scored_marks": 55.3}, headers=auth)
    assert r.status_code == 200 and r.json()["score_percent"] == 55.3


def test_links_must_be_your_own(client, auth):
    assert post_status(client, auth, exam_id=FAKE_ID) == 404
    assert post_status(client, auth, exam_id="bad") == 404
    assert post_status(client, auth, weak_subject_ids=[FAKE_ID]) == 404
    assert post_status(client, auth, weak_subject_ids=["bad"]) == 404


def test_limit(client, auth, monkeypatch):
    monkeypatch.setattr(mock_routes, "MAX_MOCK_TESTS_PER_USER", 2)
    add(client, auth)
    add(client, auth)
    r = client.post(URL, json=BASE, headers=auth)
    assert r.status_code == 400 and "at most" in r.json()["detail"]


# ---------- list ----------
def test_list_newest_first_with_exam_filter_and_paging(client, auth):
    exam, _, _ = add_syllabus(client, auth)
    add(client, auth, name="Old", date="2027-01-01")
    add(client, auth, name="New UPSC", date="2027-03-01", exam_id=exam["id"])
    add(client, auth, name="Same day later", date="2027-03-01")
    data = client.get(URL, headers=auth).json()
    assert [t["name"] for t in data["items"]] == ["Same day later", "New UPSC", "Old"] and data["total"] == 3
    assert [t["name"] for t in client.get(URL, params={"exam_id": exam["id"]}, headers=auth).json()["items"]] == ["New UPSC"]
    page2 = client.get(URL, params={"limit": 2, "skip": 2}, headers=auth).json()
    assert [t["name"] for t in page2["items"]] == ["Old"]
    assert client.get(URL, params={"exam_id": "bad"}, headers=auth).status_code == 404


# ---------- summary ----------
def test_empty_summary(client, auth):
    assert summary(client, auth) == {
        "count": 0, "average_score_percent": None, "best": None, "latest": None,
        "average_accuracy_percent": None, "trend": [], "weak_subjects": [], "subject_performance": [],
    }  # fmt: skip


def test_summary_numbers_trend_and_weak_subjects(client, auth):
    exam, polity, economy = add_syllabus(client, auth)
    add(client, auth, name="T1", date="2027-01-10", scored_marks=100, weak_subject_ids=[polity["id"], economy["id"]])  # 50%
    add(client, auth, name="T3", date="2027-03-10", scored_marks=140, weak_subject_ids=[polity["id"]], exam_id=exam["id"])  # 70%
    add(client, auth, name="T2", date="2027-02-10", scored_marks=120, attempted=0, correct=0, wrong=0, weak_subject_ids=[polity["id"]])  # 60%

    s = summary(client, auth)
    assert s["count"] == 3
    assert s["average_score_percent"] == 60.0
    assert s["best"]["name"] == "T3" and s["best"]["score_percent"] == 70.0
    assert s["latest"]["name"] == "T3"  # by test date, not by when it was added
    assert s["average_accuracy_percent"] == 75.0  # T2 attempted nothing, so it is left out
    assert [p["name"] for p in s["trend"]] == ["T1", "T2", "T3"]  # oldest first
    assert s["trend"][1]["accuracy_percent"] is None
    assert s["weak_subjects"] == [
        {"id": polity["id"], "name": "Polity", "count": 3},
        {"id": economy["id"], "name": "Economy", "count": 1},
    ]
    assert summary(client, auth, exam_id=exam["id"])["count"] == 1


def test_trend_has_the_last_20_tests(client, auth):
    for i in range(22):
        add(client, auth, name=f"T{i:02d}", date=f"2027-01-{i + 1:02d}")
    s = summary(client, auth)
    assert s["count"] == 22 and len(s["trend"]) == 20
    assert s["trend"][0]["name"] == "T02" and s["trend"][-1]["name"] == "T21"


# ---------- deleting syllabus items keeps the tests ----------
def test_deleting_a_subject_removes_it_from_weak_subjects(client, auth):
    _, polity, economy = add_syllabus(client, auth)
    t = add(client, auth, weak_subject_ids=[polity["id"], economy["id"]])
    client.delete(f"/api/subjects/{polity['id']}", headers=auth)
    got = client.get(URL, headers=auth).json()["items"][0]
    assert got["id"] == t["id"] and got["weak_subjects"] == [{"id": economy["id"], "name": "Economy"}]
    assert [w["name"] for w in summary(client, auth)["weak_subjects"]] == ["Economy"]


def test_deleting_an_exam_keeps_its_tests_unlinked(client, auth):
    exam, polity, _ = add_syllabus(client, auth)
    add(client, auth, exam_id=exam["id"], weak_subject_ids=[polity["id"]])
    client.delete(f"/api/exams/{exam['id']}", headers=auth)
    got = client.get(URL, headers=auth).json()["items"]
    assert len(got) == 1 and got[0]["exam_id"] is None and got[0]["weak_subjects"] == []


# ---------- bad ids ----------
@pytest.mark.parametrize("bad_id", ["not-an-id", "123", FAKE_ID])
def test_bad_or_missing_ids_return_404(client, auth, bad_id):
    assert client.patch(f"{URL}/{bad_id}", json={"name": "x"}, headers=auth).status_code == 404
    assert client.delete(f"{URL}/{bad_id}", headers=auth).status_code == 404


# ---------- user A can't touch user B's data ----------
def test_users_cannot_see_or_change_each_others_tests(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    exam, polity, _ = add_syllabus(client, a)
    t = add(client, a, exam_id=exam["id"], weak_subject_ids=[polity["id"]])

    assert client.get(URL, headers=b).json() == {"items": [], "total": 0}
    assert summary(client, b)["count"] == 0
    assert client.patch(f"{URL}/{t['id']}", json={"name": "hacked"}, headers=b).status_code == 404
    assert client.delete(f"{URL}/{t['id']}", headers=b).status_code == 404
    assert post_status(client, b, exam_id=exam["id"]) == 404
    assert post_status(client, b, weak_subject_ids=[polity["id"]]) == 404
    assert client.get(URL, params={"exam_id": exam["id"]}, headers=b).status_code == 404

    mine = client.get(URL, headers=a).json()["items"]
    assert [x["name"] for x in mine] == ["Test 1"] and mine[0]["weak_subjects"][0]["name"] == "Polity"


# ---------- update #11: marks per subject ----------
def test_sections_are_saved_with_percentages_and_subject_names(client, auth):
    _, polity, economy = add_syllabus(client, auth)
    t = add(client, auth, sections=[
        {"name": "Polity", "subject_id": polity["id"], "total_marks": 100, "scored_marks": 70},
        {"name": "Economy", "subject_id": economy["id"], "total_marks": 50, "scored_marks": 15},
        {"name": "CSAT", "total_marks": 50, "scored_marks": 25.6},
    ])  # fmt: skip
    assert [(s["name"], s["score_percent"]) for s in t["sections"]] == [("Polity", 70.0), ("Economy", 30.0), ("CSAT", 51.2)]
    assert t["sections"][0]["subject_name"] == "Polity" and t["sections"][2]["subject_id"] is None
    r = client.patch(f"{URL}/{t['id']}", json={"sections": []}, headers=auth)
    assert r.status_code == 200 and r.json()["sections"] == []


def test_section_rules(client, auth):
    too_much = [{"name": "A", "total_marks": 150, "scored_marks": 10}, {"name": "B", "total_marks": 60, "scored_marks": 10}]
    assert post_status(client, auth, sections=too_much) == 422  # 210 > 200
    assert post_status(client, auth, sections=[{"name": "A", "total_marks": 50, "scored_marks": 60}]) == 422
    assert post_status(client, auth, sections=[{"name": " ", "total_marks": 50, "scored_marks": 10}]) == 422
    assert post_status(client, auth, sections=[{"name": "A", "total_marks": 50, "scored_marks": 10, "subject_id": FAKE_ID}]) == 404
    t = add(client, auth, sections=[{"name": "A", "total_marks": 100, "scored_marks": 50}])
    r = client.patch(f"{URL}/{t['id']}", json={"total_marks": 80, "scored_marks": 40}, headers=auth)
    assert r.status_code == 422  # the sections no longer fit inside the test


def test_subject_performance_in_the_summary(client, auth):
    _, polity, _ = add_syllabus(client, auth)
    add(client, auth, name="T1", sections=[
        {"name": "Polity", "subject_id": polity["id"], "total_marks": 100, "scored_marks": 80},
        {"name": "CSAT", "total_marks": 100, "scored_marks": 30},
    ])  # fmt: skip
    add(client, auth, name="T2", sections=[
        {"name": "Polity", "subject_id": polity["id"], "total_marks": 100, "scored_marks": 60},
        {"name": "csat", "total_marks": 50, "scored_marks": 20},
    ])  # fmt: skip
    perf = summary(client, auth)["subject_performance"]
    assert [(p["name"], p["tests"], p["average_percent"]) for p in perf] == [("CSAT", 2, 35.0), ("Polity", 2, 70.0)]
    assert perf[1]["subject_id"] == polity["id"]
