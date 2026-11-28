"""Run with:  pytest -q   (uses an in-memory fake DB, no Atlas needed)"""

from fastapi.testclient import TestClient
from app.main import app


def test_register_login_me():
    with TestClient(app) as c:

        r = c.post("/api/auth/register", json={"name": "Ravi", "email": "Ravi@Test.com",
                                               "password": "secret123", "target_exam": "UPSC CSE 2027"})
        assert r.status_code == 201, r.text
        assert r.json()["email"] == "ravi@test.com"

        assert c.post("/api/auth/register", json={"name": "Ravi", "email": "ravi@test.com",
                                                  "password": "secret123"}).status_code == 409

        assert c.post("/api/auth/login", data={"username": "ravi@test.com", "password": "bad"}).status_code == 401
        r = c.post("/api/auth/login", data={"username": "ravi@test.com", "password": "secret123"})
        assert r.status_code == 200
        token = r.json()["access_token"]

        assert c.get("/api/auth/me").status_code == 401
        r = c.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200 and r.json()["name"] == "Ravi"
        assert c.get("/api/health").json() == {"status": "ok"}
