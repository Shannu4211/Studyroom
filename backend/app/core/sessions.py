"""Login sessions (update #16): one small record per logged-in device.

The login token carries the session's id ("sid"). Logging a device out deletes its record, and from
then on that token is refused, so you can see where you are logged in and log out other devices.
Records expire by themselves (a TTL index on expires_at) when the token would have expired anyway.
"""
from datetime import datetime, timedelta, timezone

from app.core.config import settings

SEEN_EVERY = timedelta(minutes=10)  # update "last active" at most this often (saves database writes)


def device_label(user_agent: str) -> str:
    """'Chrome on Android', 'Safari on iPhone'... from the browser's User-Agent text."""
    ua = user_agent or ""
    if "Edg/" in ua:
        browser = "Edge"
    elif "OPR/" in ua or "Opera" in ua:
        browser = "Opera"
    elif "Firefox/" in ua or "FxiOS" in ua:
        browser = "Firefox"
    elif "Chrome/" in ua or "CriOS" in ua:
        browser = "Chrome"
    elif "Safari/" in ua:
        browser = "Safari"
    else:
        browser = "A browser"
    if "iPhone" in ua:
        system = "iPhone"
    elif "iPad" in ua:
        system = "iPad"
    elif "Android" in ua:
        system = "Android"
    elif "Windows" in ua:
        system = "Windows"
    elif "Mac OS" in ua or "Macintosh" in ua:
        system = "Mac"
    elif "Linux" in ua:
        system = "Linux"
    else:
        return browser
    return f"{browser} on {system}"


async def create_session(db, user_id, user_agent: str):
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": user_id,
        "user_agent": (user_agent or "")[:300],
        "created_at": now,
        "last_seen_at": now,
        "expires_at": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return (await db.auth_sessions.insert_one(doc)).inserted_id
