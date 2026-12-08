"""Update #13: daily reminders by web push. Sending is replaced by a fake, so nothing leaves the computer.

Run with:  pytest -q
"""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.routes import reminders

SUB = {"endpoint": "https://push.example.com/abc", "keys": {"p256dh": "key", "auth": "secret"}}


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def push_on(monkeypatch):
    """Pretend the server has push keys and a cron secret; record what would be sent."""
    monkeypatch.setattr(settings, "vapid_public_key", "PUBLIC")
    monkeypatch.setattr(settings, "vapid_private_key", "PRIVATE")
    monkeypatch.setattr(settings, "cron_secret", "cron-key")
    sent = []

    def fake_send(subscription, payload):
        sent.append((subscription["endpoint"], payload))
        return 410 if "gone" in subscription["endpoint"] else 201

    monkeypatch.setattr(reminders, "send_push", fake_send)
    return sent


def make_user(client, name="Ravi", email="ravi@test.com"):
    client.post("/api/auth/register", json={"name": name, "email": email, "password": "secret123"})
    token = client.post("/api/auth/login", data={"username": email, "password": "secret123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def run(client, key="cron-key"):
    return client.post("/api/reminders/run", headers={"X-Cron-Key": key})


def local_time_now(offset_minutes, delta_minutes=0):
    """'HH:MM' for now (+ delta) in a time zone offset_minutes from UTC."""
    t = datetime.now(timezone.utc) + timedelta(minutes=offset_minutes + delta_minutes)
    return t.strftime("%H:%M")


def test_switched_off_when_the_server_has_no_keys(client):
    auth = make_user(client)
    config = client.get("/api/reminders/config", headers=auth).json()
    assert config["available"] is False and config["public_key"] is None
    assert client.post("/api/reminders/subscribe", json=SUB, headers=auth).status_code == 503
    assert run(client).status_code == 403  # no CRON_SECRET set


def test_settings_and_devices(client, push_on):
    auth = make_user(client)
    config = client.get("/api/reminders/config", headers=auth).json()
    assert config == {"available": True, "public_key": "PUBLIC", "enabled": False, "time": "07:00", "tz_offset_minutes": 330, "devices": 0}

    r = client.patch("/api/reminders/settings", json={"enabled": True, "time": "06:30", "tz_offset_minutes": 330}, headers=auth)
    assert r.json()["enabled"] is True and r.json()["time"] == "06:30"
    assert client.patch("/api/reminders/settings", json={"time": "25:00"}, headers=auth).status_code == 422
    assert client.patch("/api/reminders/settings", json={"tz_offset_minutes": 2000}, headers=auth).status_code == 422

    assert client.post("/api/reminders/subscribe", json=SUB, headers=auth).status_code == 204
    assert client.post("/api/reminders/subscribe", json=SUB, headers=auth).status_code == 204  # same device: no duplicate
    assert client.get("/api/reminders/config", headers=auth).json()["devices"] == 1
    bad = {**SUB, "endpoint": "http://not-secure.example.com/x"}
    assert client.post("/api/reminders/subscribe", json=bad, headers=auth).status_code == 422
    assert client.post("/api/reminders/unsubscribe", json={"endpoint": SUB["endpoint"]}, headers=auth).status_code == 204
    assert client.get("/api/reminders/config", headers=auth).json()["devices"] == 0


def test_device_limit(client, push_on, monkeypatch):
    monkeypatch.setattr(reminders, "MAX_DEVICES", 1)
    auth = make_user(client)
    client.post("/api/reminders/subscribe", json=SUB, headers=auth)
    other = {**SUB, "endpoint": "https://push.example.com/second"}
    assert client.post("/api/reminders/subscribe", json=other, headers=auth).status_code == 400


def test_test_notification(client, push_on):
    auth = make_user(client)
    client.post("/api/reminders/subscribe", json=SUB, headers=auth)
    assert client.post("/api/reminders/test", headers=auth).json() == {"sent": 1}
    assert push_on[-1][1]["title"].endswith("Test reminder")


def test_the_scheduler_needs_the_secret(client, push_on):
    assert run(client, key="wrong").status_code == 403
    assert client.post("/api/reminders/run").status_code == 403
    assert client.post("/api/reminders/run", params={"key": "cron-key"}).status_code == 200  # query works too


def test_reminder_is_sent_once_when_its_time_comes(client, push_on):
    auth = make_user(client)
    client.patch("/api/reminders/settings", json={"enabled": True, "time": local_time_now(330, -5), "tz_offset_minutes": 330}, headers=auth)
    client.post("/api/reminders/subscribe", json=SUB, headers=auth)
    client.patch("/api/auth/me", json={"daily_goal_minutes": 120}, headers=auth)

    assert run(client).json() == {"checked": 1, "reminded": 1}
    endpoint, payload = push_on[-1]
    assert endpoint == SUB["endpoint"] and payload["url"] == "/"
    assert "2 h to your daily goal" in payload["body"]

    assert run(client).json() == {"checked": 1, "reminded": 0}  # not twice on the same day
    assert len(push_on) == 1


def test_no_reminder_before_its_time_or_long_after(client, push_on):
    auth = make_user(client)
    client.post("/api/reminders/subscribe", json=SUB, headers=auth)
    client.patch("/api/reminders/settings", json={"enabled": True, "time": local_time_now(0, 30), "tz_offset_minutes": 0}, headers=auth)
    assert run(client).json()["reminded"] == 0  # in 30 minutes: not yet
    client.patch("/api/reminders/settings", json={"time": local_time_now(0, -7 * 60)}, headers=auth)
    assert run(client).json()["reminded"] == 0  # 7 hours late (scheduler was down): skip today
    assert push_on == []


def test_gone_devices_are_forgotten(client, push_on):
    auth = make_user(client)
    client.post("/api/reminders/subscribe", json={**SUB, "endpoint": "https://push.example.com/gone"}, headers=auth)
    assert client.post("/api/reminders/test", headers=auth).json() == {"sent": 0}
    assert client.get("/api/reminders/config", headers=auth).json()["devices"] == 0


def test_reminders_only_go_to_their_owner(client, push_on):
    a = make_user(client, "Alice", "alice@test.com")
    b = make_user(client, "Bob", "bob@test.com")
    client.post("/api/reminders/subscribe", json=SUB, headers=a)
    assert client.get("/api/reminders/config", headers=b).json()["devices"] == 0
    client.post("/api/reminders/unsubscribe", json={"endpoint": SUB["endpoint"]}, headers=b)  # Bob can't remove Alice's device
    assert client.get("/api/reminders/config", headers=a).json()["devices"] == 1
    assert client.post("/api/reminders/test", headers=b).json() == {"sent": 0}
