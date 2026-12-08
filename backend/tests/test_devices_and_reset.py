"""Update #16 (devices you are logged in on) and #15 (forgot password). Emails are faked.

Run with:  pytest -q
"""
import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core import mailer
from app.core.config import settings
from app.core.sessions import device_label
from app.main import app

ANDROID = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0"


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client, email="ravi@test.com", password="secret123"):
    client.post("/api/auth/register", json={"name": "Ravi", "email": email, "password": password})


def login(client, email="ravi@test.com", password="secret123", agent=ANDROID):
    r = client.post("/api/auth/login", data={"username": email, "password": password}, headers={"User-Agent": agent})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------- #16 devices ----------
def test_device_labels():
    assert device_label(ANDROID) == "Chrome on Android"
    assert device_label(WINDOWS) == "Edge on Windows"
    assert device_label("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit Version/17.0 Mobile Safari/604.1") == "Safari on iPhone"
    assert device_label("") == "A browser"


def test_each_login_is_a_device_and_the_current_one_is_marked(client):
    register(client)
    phone = login(client, agent=ANDROID)
    laptop = login(client, agent=WINDOWS)
    devices = client.get("/api/auth/sessions", headers=laptop).json()
    assert {d["device"] for d in devices} == {"Chrome on Android", "Edge on Windows"}
    assert [d["device"] for d in devices if d["current"]] == ["Edge on Windows"]
    assert client.get("/api/auth/me", headers=phone).status_code == 200


def test_logging_out_one_device(client):
    register(client)
    phone = login(client, agent=ANDROID)
    laptop = login(client, agent=WINDOWS)
    phone_id = next(d["id"] for d in client.get("/api/auth/sessions", headers=laptop).json() if not d["current"])
    assert client.delete(f"/api/auth/sessions/{phone_id}", headers=laptop).status_code == 204
    assert client.get("/api/auth/me", headers=phone).status_code == 401  # that device is logged out
    assert client.get("/api/auth/me", headers=laptop).status_code == 200


def test_log_out_makes_the_token_useless(client):
    register(client)
    auth = login(client)
    assert client.post("/api/auth/logout", headers=auth).status_code == 204
    assert client.get("/api/auth/me", headers=auth).status_code == 401  # even if someone copied it


def test_log_out_all_other_devices(client):
    register(client)
    phone = login(client, agent=ANDROID)
    laptop = login(client, agent=WINDOWS)
    r = client.post("/api/auth/logout-others", headers=laptop)
    assert r.status_code == 200
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=phone).status_code == 401
    assert client.get("/api/auth/me", headers=laptop).status_code == 401  # old token replaced by the fresh one
    devices = client.get("/api/auth/sessions", headers=fresh).json()
    assert len(devices) == 1 and devices[0]["current"] and devices[0]["device"] == "Edge on Windows"


def test_changing_the_password_keeps_this_device_only(client):
    register(client)
    phone = login(client, agent=ANDROID)
    laptop = login(client, agent=WINDOWS)
    r = client.post("/api/auth/change-password", json={"current_password": "secret123", "new_password": "newpass99"}, headers=laptop)
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=phone).status_code == 401
    assert [d["device"] for d in client.get("/api/auth/sessions", headers=fresh).json()] == ["Edge on Windows"]


def test_devices_are_private(client):
    register(client, "alice@test.com")
    register(client, "bob@test.com")
    alice = login(client, "alice@test.com")
    bob = login(client, "bob@test.com")
    alice_device = client.get("/api/auth/sessions", headers=alice).json()[0]["id"]
    assert [d["id"] for d in client.get("/api/auth/sessions", headers=bob).json()] != [alice_device]
    assert client.delete(f"/api/auth/sessions/{alice_device}", headers=bob).status_code == 404
    assert client.get("/api/auth/me", headers=alice).status_code == 200
    assert client.delete("/api/auth/sessions/not-an-id", headers=bob).status_code == 404


# ---------- #15 forgot password ----------
@pytest.fixture
def email_on(monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "test-key")
    monkeypatch.setattr(settings, "mail_from", "studyroom@example.com")
    monkeypatch.setattr(settings, "frontend_url", "https://my-studyroom.netlify.app/")
    sent = []
    monkeypatch.setattr(mailer, "send_email", lambda to, subject, text, html: sent.append({"to": to, "text": text}) or True)
    return sent


def token_from(mail):
    return re.search(r"reset-password\?token=([A-Za-z0-9_-]+)", mail["text"]).group(1)


def test_features_say_what_is_switched_on(client, email_on):
    assert client.get("/api/auth/features").json() == {"password_reset": True, "reminders": False}


def test_reset_is_off_without_settings(client):
    assert client.get("/api/auth/features").json()["password_reset"] is False
    assert client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"}).status_code == 503


def test_the_whole_reset_journey(client, email_on):
    register(client)
    other_device = login(client)
    r = client.post("/api/auth/forgot-password", json={"email": "RAVI@test.com"})
    assert r.status_code == 202 and "If that email has an account" in r.json()["detail"]
    assert len(email_on) == 1 and email_on[0]["to"] == "ravi@test.com"
    assert "https://my-studyroom.netlify.app/reset-password?token=" in email_on[0]["text"]

    token = token_from(email_on[0])
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "brandnew99"}).status_code == 204
    assert client.get("/api/auth/me", headers=other_device).status_code == 401  # every device logged out
    assert client.post("/api/auth/login", data={"username": "ravi@test.com", "password": "secret123"}).status_code == 401
    login(client, password="brandnew99")
    # the link works only once
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "another99"}).status_code == 400


def test_unknown_emails_get_the_same_answer_and_no_mail(client, email_on):
    r = client.post("/api/auth/forgot-password", json={"email": "nobody@test.com"})
    assert r.status_code == 202 and "If that email has an account" in r.json()["detail"]
    assert email_on == []


def test_a_new_link_cancels_the_old_one_and_links_expire(client, email_on, fake_db):
    register(client)
    client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"})
    client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"})
    first, second = token_from(email_on[0]), token_from(email_on[1])
    assert client.post("/api/auth/reset-password", json={"token": first, "new_password": "brandnew99"}).status_code == 400
    fake_db._db["password_resets"].update_many({}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    assert client.post("/api/auth/reset-password", json={"token": second, "new_password": "brandnew99"}).status_code == 400


def test_only_a_hash_of_the_link_is_stored(client, email_on, fake_db):
    register(client)
    client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"})
    stored = fake_db._db["password_resets"].find_one()
    assert token_from(email_on[0]) not in str(stored)


def test_reset_rules_and_limits(client, email_on):
    register(client)
    assert client.post("/api/auth/reset-password", json={"token": "x" * 30, "new_password": "brandnew99"}).status_code == 400
    assert client.post("/api/auth/forgot-password", json={"email": "not-an-email"}).status_code == 422
    client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"})
    assert client.post("/api/auth/reset-password", json={"token": token_from(email_on[0]), "new_password": "short"}).status_code == 422
    for _ in range(2):
        client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"})
    assert client.post("/api/auth/forgot-password", json={"email": "ravi@test.com"}).status_code == 429  # 3 per hour
