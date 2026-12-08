"""Update #14: delete my account. Run with:  pytest -q"""
import pytest
from fastapi.testclient import TestClient

from app.core.user_data import PRIVATE_COLLECTIONS, USER_COLLECTIONS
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
    client.post(f"/api/subjects/{subject['id']}/topics", json={"name": "Preamble"}, headers=auth)
    client.post("/api/notes", json={"title": "N"}, headers=auth)
    client.post("/api/tasks", json={"title": "T", "date": "2027-03-10"}, headers=auth)
    client.post("/api/resources", json={"title": "R", "type": "book"}, headers=auth)
    client.post("/api/current-affairs", json={"title": "C", "date": "2027-03-10", "category": "other"}, headers=auth)
    client.post("/api/pyqs", json={"year": 2023, "question": "Q"}, headers=auth)
    client.post("/api/mock-tests", json={"name": "M", "date": "2027-03-10", "total_marks": 10, "scored_marks": 5, "attempted": 1, "correct": 1, "wrong": 0}, headers=auth)


def delete(client, auth, password="secret123", confirm="DELETE"):
    return client.post("/api/auth/delete-account", json={"password": password, "confirm": confirm}, headers=auth)


def test_delete_account_removes_everything_and_only_your_things(client, fake_db):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    fill(client, a)
    fill(client, b)
    before = {name: fake_db._db[name].count_documents({}) for name in USER_COLLECTIONS}

    assert delete(client, a).status_code == 204
    assert client.get("/api/auth/me", headers=a).status_code == 401  # the old login no longer works
    assert client.post("/api/auth/login", data={"username": "alice@test.com", "password": "secret123"}).status_code == 401
    assert fake_db._db["users"].count_documents({"email": "alice@test.com"}) == 0
    # Exactly half of every collection is gone (Alice's), and Bob still has all of his
    for name in USER_COLLECTIONS:
        assert fake_db._db[name].count_documents({}) == before[name] // 2, name
    assert client.get("/api/exams", headers=b).json()[0]["name"] == "UPSC"


def test_private_records_are_removed_too(client, fake_db):
    a = make_user(client)
    me = client.get("/api/auth/me", headers=a).json()["id"]
    from bson import ObjectId

    for name in PRIVATE_COLLECTIONS:
        fake_db._db[name].insert_one({"user_id": ObjectId(me), "endpoint": f"https://x/{name}"})
    delete(client, a)
    for name in PRIVATE_COLLECTIONS:
        assert fake_db._db[name].count_documents({}) == 0, name


def test_needs_the_password_and_the_word_delete(client):
    a = make_user(client)
    assert delete(client, a, confirm="delete").status_code == 400
    assert delete(client, a, confirm="yes").status_code == 400
    r = delete(client, a, password="wrong-one")
    assert r.status_code == 400 and "password" in r.json()["detail"]
    assert client.get("/api/auth/me", headers=a).status_code == 200  # still there
    assert client.post("/api/auth/delete-account", json={"password": "secret123", "confirm": "DELETE"}).status_code == 401


def test_wrong_passwords_are_rate_limited(client):
    a = make_user(client)
    for _ in range(5):
        delete(client, a, password="wrong-one")
    assert delete(client, a).status_code == 429


def test_the_email_can_be_used_again_afterwards(client):
    a = make_user(client)
    delete(client, a)
    r = client.post("/api/auth/register", json={"name": "Ravi", "email": "ravi@test.com", "password": "secret123"})
    assert r.status_code == 201
