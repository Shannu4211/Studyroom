"""Update #3: download my data (JSON) and mock tests (CSV). Run with:  pytest -q"""
import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from app.core.user_data import USER_COLLECTIONS
from app.main import app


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


def fill_some_data(client, auth, prefix=""):
    exam = client.post("/api/exams", json={"name": f"{prefix}UPSC"}, headers=auth).json()
    subject = client.post(f"/api/exams/{exam['id']}/subjects", json={"name": f"{prefix}Polity"}, headers=auth).json()
    client.post(f"/api/subjects/{subject['id']}/topics", json={"name": f"{prefix}Preamble"}, headers=auth)
    client.post("/api/notes", json={"title": f"{prefix}My note", "content": "<p>hi</p>"}, headers=auth)
    client.post("/api/tasks", json={"title": f"{prefix}Read", "date": "2027-03-10"}, headers=auth)
    client.post(
        "/api/mock-tests",
        json={"name": f"{prefix}Test 1", "date": "2027-03-10", "total_marks": 200, "scored_marks": -6.6,
              "attempted": 10, "correct": 0, "wrong": 10, "exam_id": exam["id"], "weak_subject_ids": [subject["id"]],
              "notes": "=HYPERLINK(\"http://evil\")"},
        headers=auth,
    )  # fmt: skip
    return exam, subject


def test_export_needs_login(client):
    assert client.get("/api/export").status_code == 401
    assert client.get("/api/export/mock-tests.csv").status_code == 401


def test_export_contains_everything_you_saved(client, auth):
    exam, subject = fill_some_data(client, auth)
    r = client.get("/api/export", headers=auth)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert "attachment" in r.headers["content-disposition"] and ".json" in r.headers["content-disposition"]
    data = json.loads(r.content)

    assert data["app"] == "Virtual Study Room" and data["export_version"] == 1
    assert data["profile"]["email"] == "ravi@test.com"
    for name in USER_COLLECTIONS:
        assert name in data, name
    assert [e["name"] for e in data["exams"]] == ["UPSC"]
    assert data["exams"][0]["_id"] == exam["id"]  # ids are plain strings
    assert data["topics"][0]["subject_id"] == subject["id"]
    assert data["notes"][0]["title"] == "My note"
    assert data["mock_tests"][0]["scored_marks"] == -6.6
    assert isinstance(data["exams"][0]["created_at"], str)  # dates are ISO text


def test_export_never_includes_secrets_or_owner_ids(client, auth):
    fill_some_data(client, auth)
    text = client.get("/api/export", headers=auth).text
    data = json.loads(text)
    assert "password_hash" not in text and "token_version" not in text
    assert all("user_id" not in doc for name in USER_COLLECTIONS for doc in data[name])


def test_mock_tests_csv(client, auth):
    fill_some_data(client, auth)
    r = client.get("/api/export/mock-tests.csv", headers=auth)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    text = r.content.decode("utf-8-sig")  # starts with a BOM so Excel reads it as UTF-8
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][:6] == ["date", "name", "exam", "total_marks", "scored_marks", "score_percent"]
    row = dict(zip(rows[0], rows[1]))
    assert row["name"] == "Test 1" and row["exam"] == "UPSC" and row["weak_subjects"] == "Polity"
    assert row["scored_marks"] == "-6.6"  # a negative NUMBER is left alone
    assert row["score_percent"] == "-3.3" and row["accuracy_percent"] == "0.0"
    assert row["notes"].startswith("'=")  # a formula in TEXT is made harmless


def test_export_only_has_your_own_data(client):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    fill_some_data(client, a, prefix="Alice ")
    data = client.get("/api/export", headers=b).json()
    assert data["profile"]["email"] == "bob@test.com"
    assert all(data[name] == [] for name in USER_COLLECTIONS)
    rows = list(csv.reader(io.StringIO(client.get("/api/export/mock-tests.csv", headers=b).content.decode("utf-8-sig"))))
    assert len(rows) == 1  # only the header


def test_exports_are_rate_limited(client, auth):
    for _ in range(10):
        assert client.get("/api/export", headers=auth).status_code == 200
    assert client.get("/api/export/mock-tests.csv", headers=auth).status_code == 429
