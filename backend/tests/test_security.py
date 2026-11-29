"""Phase 9: profile, password change, rate limits, request size, CORS and production settings.

Run with:  pytest -q
"""
import asyncio

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import InvalidURI, OperationFailure, ServerSelectionTimeoutError

from app.core import database, ratelimit
from app.core.config import Settings, check_settings
from app.core.ratelimit import RateLimiter
from app.main import app, create_app

STRONG_SECRET = "x" * 40


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register(client, email="ravi@test.com", password="secret123", name="Ravi"):
    return client.post("/api/auth/register", json={"name": name, "email": email, "password": password})


def login(client, email="ravi@test.com", password="secret123", headers=None):
    return client.post("/api/auth/login", data={"username": email, "password": password}, headers=headers or {})


def make_user(client, email="ravi@test.com", password="secret123"):
    register(client, email, password)
    return {"Authorization": f"Bearer {login(client, email, password).json()['access_token']}"}


# ---------- profile ----------
def test_edit_profile(client):
    auth = make_user(client)
    r = client.patch("/api/auth/me", json={"name": "  Ravi Kumar ", "target_exam": "UPSC CSE 2027"}, headers=auth)
    assert r.status_code == 200 and r.json()["name"] == "Ravi Kumar" and r.json()["target_exam"] == "UPSC CSE 2027"
    assert client.get("/api/auth/me", headers=auth).json()["target_exam"] == "UPSC CSE 2027"

    r = client.patch("/api/auth/me", json={"target_exam": ""}, headers=auth)  # "" clears it
    assert r.json()["target_exam"] is None and r.json()["name"] == "Ravi Kumar"
    r = client.patch("/api/auth/me", json={"name": None}, headers=auth)  # a name can't be cleared
    assert r.json()["name"] == "Ravi Kumar"

    assert client.patch("/api/auth/me", json={"name": "R"}, headers=auth).status_code == 422
    assert client.patch("/api/auth/me", json={"target_exam": "x" * 51}, headers=auth).status_code == 422
    assert client.patch("/api/auth/me", json={"name": "Hacker"}).status_code == 401


def test_profile_edit_only_changes_your_own_account(client):
    a = make_user(client, "alice@test.com")
    b = make_user(client, "bob@test.com")
    client.patch("/api/auth/me", json={"name": "Bob B"}, headers=b)
    assert client.get("/api/auth/me", headers=a).json()["name"] == "Ravi"


# ---------- passwords ----------
def test_new_passwords_need_8_characters(client):
    assert register(client, password="short7!").status_code == 422
    assert register(client, password="longer88").status_code == 201


def test_change_password_logs_out_other_devices(client):
    phone = make_user(client)
    laptop = {"Authorization": f"Bearer {login(client).json()['access_token']}"}

    r = client.post("/api/auth/change-password", json={"current_password": "secret123", "new_password": "newpass99"}, headers=laptop)
    assert r.status_code == 200
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}

    assert client.get("/api/auth/me", headers=phone).status_code == 401  # other device: logged out
    assert client.get("/api/auth/me", headers=laptop).status_code == 401  # the old token too
    assert client.get("/api/auth/me", headers=fresh).status_code == 200  # the new token works
    assert login(client, password="secret123").status_code == 401
    assert login(client, password="newpass99").status_code == 200


def test_change_password_checks(client):
    auth = make_user(client)
    url = "/api/auth/change-password"
    r = client.post(url, json={"current_password": "wrong-one", "new_password": "newpass99"}, headers=auth)
    assert r.status_code == 400 and "current password" in r.json()["detail"]
    assert client.post(url, json={"current_password": "secret123", "new_password": "secret123"}, headers=auth).status_code == 400
    assert client.post(url, json={"current_password": "secret123", "new_password": "short"}, headers=auth).status_code == 422
    assert client.post(url, json={"current_password": "secret123", "new_password": "newpass99"}).status_code == 401


def test_wrong_current_password_is_rate_limited(client):
    auth = make_user(client)
    body = {"current_password": "wrong-one", "new_password": "newpass99"}
    for _ in range(5):
        assert client.post("/api/auth/change-password", json=body, headers=auth).status_code == 400
    r = client.post("/api/auth/change-password", json={**body, "current_password": "secret123"}, headers=auth)
    assert r.status_code == 429  # even the right password waits now


def test_old_tokens_without_a_version_still_work(client):
    # Tokens made before Phase 9 have no "ver"; they count as version 0, like the users created before.
    import jwt
    from datetime import datetime, timedelta, timezone

    from app.core.config import settings

    make_user(client)
    me_id = client.get("/api/auth/me", headers={"Authorization": f"Bearer {login(client).json()['access_token']}"}).json()["id"]
    old = jwt.encode({"sub": me_id, "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old}"}).status_code == 200


# ---------- login rate limits ----------
def test_failed_logins_are_limited_per_email(client):
    register(client)
    for _ in range(5):
        assert login(client, password="wrong-pass").status_code == 401
    r = login(client)  # even the right password must wait now
    assert r.status_code == 429
    assert "try again" in r.json()["detail"] and int(r.headers["retry-after"]) > 0

    register(client, email="other@test.com")
    assert login(client, email="other@test.com").status_code == 200  # other accounts are not blocked


def test_a_good_login_resets_the_email_counter(client):
    register(client)
    for _ in range(4):
        login(client, password="wrong-pass")
    assert login(client).status_code == 200
    for _ in range(4):
        assert login(client, password="wrong-pass").status_code == 401  # counting starts again
    assert login(client).status_code == 200


def test_failed_logins_are_limited_per_ip(client):
    ip = {"X-Forwarded-For": "1.2.3.4"}
    for i in range(20):
        login(client, email=f"guess{i}@test.com", password="wrong-pass", headers=ip)
    register(client)
    assert login(client, headers=ip).status_code == 429  # this address tried too many accounts
    assert login(client, headers={"X-Forwarded-For": "5.6.7.8"}).status_code == 200


def test_a_faked_forwarded_address_does_not_dodge_the_limit(client):
    # The proxy adds the real address LAST, so a value the client put first is ignored.
    for i in range(20):
        login(client, email=f"guess{i}@test.com", password="wrong-pass", headers={"X-Forwarded-For": f"9.9.9.{i}, 1.2.3.4"})
    register(client)
    assert login(client, headers={"X-Forwarded-For": "8.8.8.8, 1.2.3.4"}).status_code == 429


def test_signups_are_limited_per_ip(client):
    for i in range(10):
        assert register(client, email=f"user{i}@test.com").status_code == 201
    assert register(client, email="one-more@test.com").status_code == 429


def test_rate_limiter_window():
    limiter = RateLimiter(max_attempts=2, window_seconds=60)
    limiter.hit("k", now=0)
    limiter.hit("k", now=10)
    assert limiter.retry_after("k", now=20) == 40  # the first hit expires at 60
    assert limiter.retry_after("k", now=60) == 0  # it has expired: allowed again
    assert limiter.retry_after("other", now=20) == 0
    limiter.reset("k")
    assert limiter.retry_after("k", now=11) == 0


def test_rate_limiter_memory_is_capped(monkeypatch):
    monkeypatch.setattr(ratelimit, "MAX_KEYS", 3)
    limiter = RateLimiter(max_attempts=1, window_seconds=60)
    for key in "abcd":
        limiter.hit(key, now=0)
    assert len(limiter._hits) == 3 and "a" not in limiter._hits


# ---------- request size and other limits ----------
def test_requests_over_1_mb_are_refused(client):
    auth = make_user(client)
    r = client.post("/api/notes", content=b'{"title": "' + b"x" * 1_100_000 + b'"}', headers={**auth, "Content-Type": "application/json"})
    assert r.status_code == 413 and "too large" in r.json()["detail"]


def test_overlong_login_fields_are_refused(client):
    assert login(client, email="a" * 300 + "@test.com").status_code == 401
    assert login(client, password="p" * 200).status_code == 401


def test_unknown_api_paths_give_404(client):
    assert client.get("/api/does-not-exist").status_code == 404


def test_the_root_address_answers_for_render_and_browsers(client):
    assert client.get("/").status_code == 200
    assert client.get("/").json()["status"] == "ok"
    assert client.head("/").status_code == 200
    assert client.post("/").status_code == 405  # only reading is allowed


def test_api_responses_have_the_nosniff_header(client):
    assert client.get("/api/health").headers["x-content-type-options"] == "nosniff"


# ---------- CORS ----------
def test_cors_allows_only_the_listed_website(client):
    ok = client.options("/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-credentials" not in ok.headers  # no cookies are used
    bad = client.options("/api/health", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in bad.headers


# ---------- settings checks ----------
def test_star_is_never_allowed_for_cors():
    with pytest.raises(RuntimeError, match="CORS"):
        check_settings(Settings(cors_origins="*", _env_file=None))


def test_production_needs_a_strong_secret():
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        check_settings(Settings(app_env="production", _env_file=None))  # the default "change-me"
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        check_settings(Settings(app_env="production", jwt_secret="short", _env_file=None))
    check_settings(Settings(app_env="production", jwt_secret=STRONG_SECRET, cors_origins="https://my.site", _env_file=None))
    check_settings(Settings(app_env="development", _env_file=None))  # fine on your own computer


def test_production_needs_a_website_address():
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        check_settings(Settings(app_env="production", jwt_secret=STRONG_SECRET, cors_origins="", _env_file=None))


def test_cors_origins_are_cleaned():
    s = Settings(cors_origins=" https://a.site/ , https://b.site ,", _env_file=None)
    assert s.cors_origin_list == ["https://a.site", "https://b.site"]


REAL_CONNECT = database.connect  # captured before the test fixture swaps in the fake one


@pytest.mark.parametrize(
    "error, expected",
    [
        (OperationFailure("bad auth : authentication failed", 8000), "username or password"),
        (ServerSelectionTimeoutError("timed out"), "Network Access"),
        (InvalidURI("bad uri with secret-password"), "valid MongoDB address"),
    ],
)
def test_database_startup_errors_are_explained_without_leaking_the_address(monkeypatch, error, expected):
    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

    async def failing_indexes(db):
        raise error

    monkeypatch.setattr(database, "AsyncMongoClient", FakeClient)
    monkeypatch.setattr(database, "create_indexes", failing_indexes)
    monkeypatch.setattr(database, "get_db", lambda: None)
    with pytest.raises(RuntimeError) as caught:
        asyncio.run(REAL_CONNECT())
    assert expected in str(caught.value)
    assert "secret-password" not in str(caught.value)


def test_other_database_errors_are_not_hidden(monkeypatch):
    async def failing_indexes(db):
        raise OperationFailure("something else", 12345)

    monkeypatch.setattr(database, "AsyncMongoClient", lambda *a, **k: None)
    monkeypatch.setattr(database, "create_indexes", failing_indexes)
    monkeypatch.setattr(database, "get_db", lambda: None)
    with pytest.raises(OperationFailure):
        asyncio.run(REAL_CONNECT())


def test_docs_are_hidden_in_production_only():
    prod = create_app(Settings(app_env="production", jwt_secret=STRONG_SECRET, cors_origins="https://my.site", _env_file=None))
    with TestClient(prod) as c:
        assert c.get("/docs").status_code == 404
        assert c.get("/openapi.json").status_code == 404
        assert c.get("/api/health").json() == {"status": "ok"}
    with TestClient(app) as c:
        assert c.get("/docs").status_code == 200
