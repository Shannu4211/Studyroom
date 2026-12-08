"""Forgot password (update #15): get a reset link by email, then choose a new password.

Safety rules:
- The answer is always the same, so nobody can find out which emails have an account.
- The link holds a long random token. Only its SHA-256 hash is stored, so a database leak can't be used.
- A link works once and for 30 minutes. Asking again cancels the older link.
- Resetting logs out every device.
Switched off until BREVO_API_KEY, MAIL_FROM and FRONTEND_URL are set (then the login page shows "Forgot password?").
"""
import asyncio
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field

from app.core import mailer, ratelimit
from app.core.config import settings
from app.core.database import get_db
from app.core.security import hash_password
from app.core.timeutil import as_utc
from app.schemas.user import MAX_PASSWORD, MIN_PASSWORD

router = APIRouter(prefix="/api/auth", tags=["password reset"])

LINK_LIFETIME = timedelta(minutes=30)
SAME_ANSWER = "If that email has an account, a reset link is on its way. Check your inbox (and spam)."
BAD_LINK = "This reset link is invalid or has expired. Ask for a new one."


class Features(BaseModel):
    password_reset: bool
    reminders: bool


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.get("/features", response_model=Features)
async def features():
    """Which optional features this server has switched on (no login needed)."""
    return Features(password_reset=settings.password_reset_enabled, reminders=settings.push_enabled)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(data: ForgotIn, request: Request):
    if not settings.password_reset_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Password reset is not set up on this server")
    email = data.email.lower()
    ip_key, email_key = f"reset-ip:{ratelimit.client_ip(request)}", f"reset-email:{email}"
    wait = max(ratelimit.reset_by_ip.retry_after(ip_key), ratelimit.reset_by_email.retry_after(email_key))
    if wait:
        raise ratelimit.too_many(wait)
    ratelimit.reset_by_ip.hit(ip_key)
    ratelimit.reset_by_email.hit(email_key)

    db = get_db()
    user = await db.users.find_one({"email": email})
    if user:
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        await db.password_resets.delete_many({"user_id": user["_id"]})  # only the newest link works
        await db.password_resets.insert_one(
            {"user_id": user["_id"], "token_hash": _hash(token), "created_at": now, "expires_at": now + LINK_LIFETIME}
        )
        link = f"{settings.frontend_url.rstrip('/')}/reset-password?token={token}"
        text = (
            f"Hello {user['name']},\n\nSomeone (hopefully you) asked to reset your Study Room password.\n"
            f"Open this link within 30 minutes to choose a new one:\n\n{link}\n\n"
            "If you didn't ask for this, you can ignore this email: your password stays the same."
        )
        html = (
            f"<p>Hello {user['name']},</p><p>Someone (hopefully you) asked to reset your Study Room password.</p>"
            f'<p><a href="{link}">Choose a new password</a> (the link works for 30 minutes).</p>'
            "<p>If you didn't ask for this, ignore this email: your password stays the same.</p>"
        )
        # Sending can take a moment; run it in a thread so the server isn't blocked.
        await asyncio.to_thread(mailer.send_email, email, "Reset your Study Room password", text, html)
    return {"detail": SAME_ANSWER}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(data: ResetIn):
    db = get_db()
    reset = await db.password_resets.find_one({"token_hash": _hash(data.token)})
    if reset is None or as_utc(reset["expires_at"]) < datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, BAD_LINK)
    user = await db.users.find_one({"_id": reset["user_id"]})
    if user is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, BAD_LINK)

    version = user.get("token_version", 0) + 1  # every old login stops working
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"password_hash": hash_password(data.new_password), "token_version": version}})
    await db.password_resets.delete_many({"user_id": user["_id"]})  # the link can't be used again
    await db.auth_sessions.delete_many({"user_id": user["_id"]})
