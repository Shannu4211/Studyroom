"""Update #8: reorder subjects and topics. Run with:  pytest -q"""
import pytest
from fastapi.testclient import TestClient

from app.main import app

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


def setup_exam(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subjects = [client.post(f"/api/exams/{exam['id']}/subjects", json={"name": n}, headers=auth).json() for n in ("A", "B", "C")]
    topics = [client.post(f"/api/subjects/{subjects[0]['id']}/topics", json={"name": n}, headers=auth).json() for n in ("t1", "t2", "t3")]
    return exam, subjects, topics


def subject_names(client, auth, exam_id):
    return [s["name"] for s in client.get(f"/api/exams/{exam_id}/subjects", headers=auth).json()]


def topic_names(client, auth, subject_id):
    return [t["name"] for t in client.get(f"/api/subjects/{subject_id}/topics", headers=auth).json()]


def test_reorder_subjects(client, auth):
    exam, subjects, _ = setup_exam(client, auth)
    a, b, c = (s["id"] for s in subjects)
    r = client.post(f"/api/exams/{exam['id']}/subjects/reorder", json={"ids": [c, a, b]}, headers=auth)
    assert r.status_code == 204
    assert subject_names(client, auth, exam["id"]) == ["C", "A", "B"]
    # a new subject still goes to the end
    client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "D"}, headers=auth)
    assert subject_names(client, auth, exam["id"]) == ["C", "A", "B", "D"]


def test_reorder_topics(client, auth):
    _, subjects, topics = setup_exam(client, auth)
    t1, t2, t3 = (t["id"] for t in topics)
    r = client.post(f"/api/subjects/{subjects[0]['id']}/topics/reorder", json={"ids": [t2, t3, t1]}, headers=auth)
    assert r.status_code == 204
    assert topic_names(client, auth, subjects[0]["id"]) == ["t2", "t3", "t1"]


@pytest.mark.parametrize("change", ["missing", "extra", "repeated", "bad id"])
def test_an_incomplete_or_wrong_list_changes_nothing(client, auth, change):
    exam, subjects, _ = setup_exam(client, auth)
    a, b, c = (s["id"] for s in subjects)
    ids = {"missing": [a, b], "extra": [a, b, c, FAKE_ID], "repeated": [a, a, b, c], "bad id": [a, b, "nope"]}[change]
    r = client.post(f"/api/exams/{exam['id']}/subjects/reorder", json={"ids": ids}, headers=auth)
    assert r.status_code == 400 and "Reload" in r.json()["detail"]
    assert subject_names(client, auth, exam["id"]) == ["A", "B", "C"]


def test_topics_of_another_subject_cannot_be_mixed_in(client, auth):
    exam, subjects, topics = setup_exam(client, auth)
    other = client.post(f"/api/subjects/{subjects[1]['id']}/topics", json={"name": "x"}, headers=auth).json()
    ids = [t["id"] for t in topics] + [other["id"]]
    assert client.post(f"/api/subjects/{subjects[0]['id']}/topics/reorder", json={"ids": ids}, headers=auth).status_code == 400


def test_bad_parent_ids_give_404(client, auth):
    assert client.post(f"/api/exams/{FAKE_ID}/subjects/reorder", json={"ids": []}, headers=auth).status_code == 404
    assert client.post("/api/subjects/nope/topics/reorder", json={"ids": []}, headers=auth).status_code == 404


def test_users_cannot_reorder_each_others_lists(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    exam, subjects, topics = setup_exam(client, a)
    ids = [s["id"] for s in reversed(subjects)]
    assert client.post(f"/api/exams/{exam['id']}/subjects/reorder", json={"ids": ids}, headers=b).status_code == 404
    tids = [t["id"] for t in reversed(topics)]
    assert client.post(f"/api/subjects/{subjects[0]['id']}/topics/reorder", json={"ids": tids}, headers=b).status_code == 404
    assert subject_names(client, a, exam["id"]) == ["A", "B", "C"]
