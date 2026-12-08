"""Update #10: PYQ tracker. Run with:  pytest -q"""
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


def syllabus(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    topic = client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth).json()
    return exam, subject, topic


def add(client, auth, **body):
    r = client.post("/api/pyqs", json={"year": 2023, "question": "Q?", **body}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def test_crud_and_topic_link(client, auth):
    _, subject, topic = syllabus(client, auth)
    p = add(client, auth, paper=" GS 1 ", question=" What is the Preamble? ", topic_id=topic["id"])
    assert p["paper"] == "GS 1" and p["question"] == "What is the Preamble?"
    assert p["status"] == "unattempted" and p["redo"] is False
    assert p["subject_name"] == "Polity" and p["topic_name"] == "Preamble"

    u = client.patch(f"/api/pyqs/{p['id']}", json={"status": "wrong", "redo": True, "notes": "Mixed up"}, headers=auth).json()
    assert (u["status"], u["redo"], u["notes"]) == ("wrong", True, "Mixed up")
    assert client.patch(f"/api/pyqs/{p['id']}", json={"subject_id": None}, headers=auth).json()["topic_id"] is None

    assert client.delete(f"/api/pyqs/{p['id']}", headers=auth).status_code == 204
    assert client.get("/api/pyqs", headers=auth).json()["total"] == 0


def test_validation(client, auth):
    def post(**b):
        return client.post("/api/pyqs", json={"year": 2023, "question": "Q", **b}, headers=auth).status_code

    assert post(year=1900) == 422
    assert post(question="  ") == 422
    assert post(question="x" * 2001) == 422
    assert post(status="partly") == 422
    assert post(paper="p" * 51) == 422
    assert post(topic_id=FAKE_ID) == 404


def test_filters_counts_and_order(client, auth):
    _, subject, topic = syllabus(client, auth)
    add(client, auth, year=2021, question="Old one", status="correct")
    add(client, auth, year=2023, question="Federalism question", status="wrong", redo=True, topic_id=topic["id"])
    add(client, auth, year=2022, question="Rights", paper="Prelims")

    data = client.get("/api/pyqs", headers=auth).json()
    assert [p["year"] for p in data["items"]] == [2023, 2022, 2021]  # newest year first
    assert data["counts"] == {"total": 3, "correct": 1, "wrong": 1, "unattempted": 1, "redo": 1}

    def questions(**params):
        return [p["question"] for p in client.get("/api/pyqs", params=params, headers=auth).json()["items"]]

    assert questions(year=2021) == ["Old one"]
    assert questions(status="wrong") == ["Federalism question"]
    assert questions(redo=True) == ["Federalism question"]
    assert questions(topic_id=topic["id"]) == ["Federalism question"]
    assert questions(subject_id=subject["id"]) == ["Federalism question"]
    assert questions(q="prelims") == ["Rights"]  # matches the paper
    assert questions(q=".*") == []


def test_deleting_the_topic_keeps_the_pyq(client, auth):
    _, subject, topic = syllabus(client, auth)
    p = add(client, auth, topic_id=topic["id"])
    client.delete(f"/api/topics/{topic['id']}", headers=auth)
    got = client.get("/api/pyqs", headers=auth).json()["items"][0]
    assert got["id"] == p["id"] and got["topic_id"] is None and got["subject_id"] == subject["id"]
    client.delete(f"/api/subjects/{subject['id']}", headers=auth)
    assert client.get("/api/pyqs", headers=auth).json()["items"][0]["subject_id"] is None


def test_users_cannot_see_or_change_each_others_pyqs(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    _, _, topic = syllabus(client, a)
    p = add(client, a, topic_id=topic["id"])
    assert client.get("/api/pyqs", headers=b).json()["total"] == 0
    assert client.patch(f"/api/pyqs/{p['id']}", json={"status": "correct"}, headers=b).status_code == 404
    assert client.delete(f"/api/pyqs/{p['id']}", headers=b).status_code == 404
    assert client.post("/api/pyqs", json={"year": 2023, "question": "Q", "topic_id": topic["id"]}, headers=b).status_code == 404
