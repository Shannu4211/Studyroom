"""Daily study reminders by web push (update #13). Free: no email service, no paid scheduler.

How it works:
1. On a phone or computer, the app asks permission and registers the device ("subscribe").
2. cron-job.org (free) calls POST /api/reminders/run every 15 minutes with a secret key.
   That call also keeps the free Render server awake.
3. For every user whose reminder time has come (in their own time zone) and who wasn't reminded
   yet today, we send a short message: revisions due, tasks left, today's goal.

Switched off unless VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY (and CRON_SECRET for the schedule) are set.
"""
import hmac
import json
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator

from app.core import ratelimit
from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.study_stats import minutes_per_day

router = APIRouter(prefix="/api/reminders", tags=["reminders"])

MAX_DEVICES = 10
LATE_LIMIT = timedelta(hours=6)  # if the scheduler was down longer than this, skip today's reminder
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class SettingsIn(BaseModel):
    enabled: bool | None = None
    time: str | None = None  # "HH:MM" in the user's own time zone
    tz_offset_minutes: int | None = Field(default=None, ge=-720, le=840)  # India = 330

    @field_validator("time")
    @classmethod
    def _time(cls, v):
        if v is not None and not TIME_RE.match(v):
            raise ValueError("Time must look like 07:30")
        return v


class Keys(BaseModel):
    p256dh: str = Field(min_length=1, max_length=200)
    auth: str = Field(min_length=1, max_length=100)


class SubscriptionIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=1000)
    keys: Keys

    @field_validator("endpoint")
    @classmethod
    def _https(cls, v):
        if not v.startswith("https://"):
            raise ValueError("A push endpoint must start with https://")
        return v


class EndpointIn(BaseModel):
    endpoint: str = Field(min_length=10, max_length=1000)


class ReminderConfig(BaseModel):
    available: bool  # the server has push keys
    public_key: str | None = None
    enabled: bool
    time: str
    tz_offset_minutes: int
    devices: int


def _config(user: dict, devices: int) -> ReminderConfig:
    return ReminderConfig(
        available=settings.push_enabled,
        public_key=settings.vapid_public_key or None,
        enabled=user.get("reminder_enabled", False),
        time=user.get("reminder_time", "07:00"),
        tz_offset_minutes=user.get("tz_offset_minutes", 330),
        devices=devices,
    )


def _require_push() -> None:
    if not settings.push_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Reminders are not set up on this server yet")


def send_push(subscription: dict, payload: dict) -> int:
    """Send one notification. Returns the push service's status (201 = sent, 404/410 = device gone).
    Kept as its own function so the tests can replace it."""
    from pywebpush import WebPushException, webpush  # imported here: only needed when sending

    try:
        response = webpush(
            subscription_info={"endpoint": subscription["endpoint"], "keys": subscription["keys"]},
            data=json.dumps(payload),
            vapid_private_key=settings.vapid_private_key,
            vapid_claims={"sub": settings.vapid_subject},
            ttl=12 * 60 * 60,
        )
        return response.status_code
    except WebPushException as e:
        return e.response.status_code if e.response is not None else 500


async def _send_to_user(db, user_id, payload: dict) -> int:
    """Send to every device of the user; forget devices the push service says are gone. Returns how many got it."""
    sent = 0
    for sub in await db.push_subscriptions.find({"user_id": user_id}).to_list(MAX_DEVICES):
        code = send_push(sub, payload)
        if code in (404, 410):
            await db.push_subscriptions.delete_one({"_id": sub["_id"]})
        elif 200 <= code < 300:
            sent += 1
    return sent


def _duration(minutes: int) -> str:
    """85 -> "1 h 25 min", 45 -> "45 min", 120 -> "2 h"."""
    hours, mins = divmod(minutes, 60)
    if not hours:
        return f"{mins} min"
    return f"{hours} h {mins} min" if mins else f"{hours} h"


async def _message(db, user: dict, local_day: str) -> dict:
    """The reminder text: what's waiting today."""
    uid = user["_id"]
    due = await db.topics.count_documents({"user_id": uid, "next_revision_at": {"$ne": None, "$lte": local_day}})
    tasks_left = await db.tasks.count_documents({"user_id": uid, "date": local_day, "done": False})
    parts = []
    if due:
        parts.append(f"{due} revision{'s' if due != 1 else ''} due")
    if tasks_left:
        parts.append(f"{tasks_left} task{'s' if tasks_left != 1 else ''} planned")
    goal = user.get("daily_goal_minutes", 0)
    if goal:
        done = (await minutes_per_day(db, uid)).get(local_day, 0)
        parts.append("daily goal reached 🎉" if done >= goal else f"{_duration(goal - done)} to your daily goal")
    body = " · ".join(parts) if parts else "A little study today keeps your streak going."
    return {"title": "📚 Time to study", "body": body, "url": "/"}


# ---------- user endpoints ----------
@router.get("/config", response_model=ReminderConfig)
async def get_config(user: dict = Depends(get_current_user)):
    devices = await get_db().push_subscriptions.count_documents({"user_id": user["_id"]})
    return _config(user, devices)


@router.patch("/settings", response_model=ReminderConfig)
async def update_settings(data: SettingsIn, user: dict = Depends(get_current_user)):
    db = get_db()
    changes = {}
    if data.enabled is not None:
        changes["reminder_enabled"] = data.enabled
    if data.time is not None:
        changes["reminder_time"] = data.time
        changes["reminder_last_sent"] = None  # a new time: allow a reminder today
    if data.tz_offset_minutes is not None:
        changes["tz_offset_minutes"] = data.tz_offset_minutes
    if changes:
        await db.users.update_one({"_id": user["_id"]}, {"$set": changes})
        user.update(changes)
    return _config(user, await db.push_subscriptions.count_documents({"user_id": user["_id"]}))


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
async def subscribe(data: SubscriptionIn, user: dict = Depends(get_current_user)):
    """Register this device for reminders (the same device twice just updates it)."""
    _require_push()
    db = get_db()
    existing = await db.push_subscriptions.find_one({"user_id": user["_id"], "endpoint": data.endpoint})
    if existing:
        await db.push_subscriptions.update_one({"_id": existing["_id"]}, {"$set": {"keys": data.keys.model_dump()}})
    else:
        if await db.push_subscriptions.count_documents({"user_id": user["_id"]}) >= MAX_DEVICES:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Reminders can be on for at most {MAX_DEVICES} devices")
        await db.push_subscriptions.insert_one(
            {"user_id": user["_id"], "endpoint": data.endpoint, "keys": data.keys.model_dump(), "created_at": datetime.now(timezone.utc)}
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
async def unsubscribe(data: EndpointIn, user: dict = Depends(get_current_user)):
    await get_db().push_subscriptions.delete_many({"user_id": user["_id"], "endpoint": data.endpoint})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test")
async def send_test(user: dict = Depends(get_current_user)):
    """Send a test notification to all your devices now (5 per hour)."""
    _require_push()
    key = f"push-test:{user['_id']}"
    if wait := ratelimit.export_by_user.retry_after(key):
        raise ratelimit.too_many(wait)
    ratelimit.export_by_user.hit(key)
    sent = await _send_to_user(get_db(), user["_id"], {"title": "📚 Test reminder", "body": "Reminders work on this device.", "url": "/"})
    return {"sent": sent}


# ---------- the scheduler (cron-job.org) ----------
@router.post("/run")
async def run_reminders(
    key: str | None = Query(default=None, description="CRON_SECRET (or send it in the X-Cron-Key header)"),
    x_cron_key: str | None = Header(default=None),
):
    """Called every 15 minutes by cron-job.org. Sends today's reminder to everyone whose time has come."""
    given = x_cron_key or key or ""
    if not settings.cron_secret or not hmac.compare_digest(given.encode(), settings.cron_secret.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Wrong or missing key")
    if not settings.push_enabled:
        return {"checked": 0, "reminded": 0, "note": "push keys not set"}

    db = get_db()
    now = datetime.now(timezone.utc)
    checked = reminded = 0
    async for user in db.users.find({"reminder_enabled": True}):
        checked += 1
        local = now + timedelta(minutes=user.get("tz_offset_minutes", 330))
        local_day = local.date().isoformat()
        if user.get("reminder_last_sent") == local_day:
            continue
        hour, minute = (int(x) for x in user.get("reminder_time", "07:00").split(":"))
        due_at = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if not (due_at <= local < due_at + LATE_LIMIT):
            continue
        sent = await _send_to_user(db, user["_id"], await _message(db, user, local_day))
        await db.users.update_one({"_id": user["_id"]}, {"$set": {"reminder_last_sent": local_day}})
        reminded += 1 if sent else 0
    return {"checked": checked, "reminded": reminded}
