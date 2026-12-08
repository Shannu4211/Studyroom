"""Update #9: search across everything. Run with:  pytest -q"""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def make_user(client, name="Ravi", email="ravi@test.com"):
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def fill(client, auth):
    exam = client.post("/api/exams", json={"name": "UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": "Polity"}, headers=auth).json()
    client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Federalism basics"}, headers=auth)
    client.post("/api/notes", json={"title": "Notes on federalism", "content": "<p>x</p>"}, headers=auth)
    client.post("/api/resources", json={"title": "Federalism lecture", "url": "https://youtu.be/x", "type": "video"}, headers=auth)
    client.post("/api/current-affairs", json={"title": "Inter-State Council", "summary": "About federalism", "date": "2027-03-10", "category": "polity"}, headers=auth)
    client.post("/api/tasks", json={"title": "Revise federalism", "date": "2027-03-10"}, headers=auth)
    client.post("/api/mock-tests", json={"name": "Federalism mini test", "date": "2027-03-10", "total_marks": 50, "scored_marks": 30, "attempted": 20, "correct": 15, "wrong": 5}, headers=auth)
    return exam


def test_search_finds_every_kind_of_item(client):
    auth = make_user(client)
    exam = fill(client, auth)
    r = client.get("/api/search", params={"q": "FEDERAL"}, headers=auth)
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 6
    assert data["topics"][0]["title"] == "Federalism basics" and data["topics"][0]["detail"] == "Polity"
    assert data["topics"][0]["exam_id"] == exam["id"]
    assert data["notes"][0]["title"] == "Notes on federalism"
    assert data["resources"][0]["url"] == "https://youtu.be/x"
    assert data["current_affairs"][0]["date"] == "2027-03-10"  # found through its summary
    assert data["tasks"][0]["title"] == "Revise federalism"
    assert data["mock_tests"][0]["title"] == "Federalism mini test"


def test_search_rules(client):
    auth = make_user(client)
    fill(client, auth)
    assert client.get("/api/search", params={"q": "x"}, headers=auth).status_code == 422  # too short
    assert client.get("/api/search", params={"q": "y" * 101}, headers=auth).status_code == 422
    assert client.get("/api/search", params={"q": ".*"}, headers=auth).json()["total"] == 0  # not a pattern
    assert client.get("/api/search", params={"q": "federal"}).status_code == 401


def test_search_shows_at_most_5_per_kind(client):
    auth = make_user(client)
    for i in range(7):
        client.post("/api/tasks", json={"title": f"Read chapter {i}", "date": "2027-03-10"}, headers=auth)
    assert len(client.get("/api/search", params={"q": "chapter"}, headers=auth).json()["tasks"]) == 5


def test_search_only_finds_your_own_things(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    fill(client, a)
    assert client.get("/api/search", params={"q": "federal"}, headers=b).json()["total"] == 0
