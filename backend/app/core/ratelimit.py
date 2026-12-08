"""A small in-memory rate limiter (no extra services).

It counts attempts per key (e.g. an email or an IP address) inside a time window.
It lives in the server's memory, so it resets when the server restarts. That is fine for
one free Render server. (With several servers you would need a shared store such as Redis.)
"""
import math
import time
from collections import deque

from fastapi import HTTPException, Request, status

MAX_KEYS = 10_000  # never let the memory grow without limit


class RateLimiter:
    def __init__(self, max_attempts: int, window_seconds: int):
        self.max_attempts = max_attempts
        self.window = window_seconds
        self._hits: dict[str, deque] = {}

    def _prune(self, key: str, now: float) -> deque | None:
        hits = self._hits.get(key)
        if hits is None:
            return None
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if not hits:
            del self._hits[key]
            return None
        return hits

    def retry_after(self, key: str, now: float | None = None) -> int:
        """Seconds to wait before the next attempt is allowed (0 = allowed now)."""
        now = time.monotonic() if now is None else now
        hits = self._prune(key, now)
        if hits is None or len(hits) < self.max_attempts:
            return 0
        return max(1, math.ceil(hits[0] + self.window - now))

    def hit(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        if key not in self._hits and len(self._hits) >= MAX_KEYS:
            self._hits.pop(next(iter(self._hits)))  # forget the oldest key
        self._hits.setdefault(key, deque()).append(now)

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)

    def clear(self) -> None:
        self._hits.clear()


# The limits used by the auth routes.
login_by_email = RateLimiter(max_attempts=5, window_seconds=15 * 60)  # failed logins per email
login_by_ip = RateLimiter(max_attempts=20, window_seconds=15 * 60)  # failed logins per IP address
register_by_ip = RateLimiter(max_attempts=10, window_seconds=60 * 60)  # sign-ups per IP address
password_by_user = RateLimiter(max_attempts=5, window_seconds=15 * 60)  # wrong "current password" per user
export_by_user = RateLimiter(max_attempts=10, window_seconds=60 * 60)  # data downloads per user
reset_by_email = RateLimiter(max_attempts=3, window_seconds=60 * 60)  # reset emails per address
reset_by_ip = RateLimiter(max_attempts=10, window_seconds=60 * 60)  # reset requests per IP address

ALL = (login_by_email, login_by_ip, register_by_ip, password_by_user, export_by_user, reset_by_email, reset_by_ip)


def reset_all() -> None:
    """Used by the tests."""
    for limiter in ALL:
        limiter.clear()


def client_ip(request: Request) -> str:
    """The visitor's IP address. Behind Render's proxy the real one is the LAST entry of
    X-Forwarded-For (the one the proxy added itself; earlier entries can be faked)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def too_many(seconds: int) -> HTTPException:
    minutes = max(1, math.ceil(seconds / 60))
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Too many attempts. Please try again in {minutes} minute{'s' if minutes != 1 else ''}.",
        headers={"Retry-After": str(seconds)},
    )
