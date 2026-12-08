from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.database import get_db
from app.core.sessions import SEEN_EVERY

password_hash = PasswordHash.recommended()  # Argon2
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: str, token_version: int = 0, session_id=None) -> str:
    """`ver` is the user's token_version. Changing the password raises it, so every older
    token (e.g. on another phone or laptop) stops working.
    `sid` is the login session (one per device), so a single device can be logged out."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": user_id, "exp": expire, "ver": token_version}
    if session_id is not None:
        payload["sid"] = str(session_id)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """Use as a dependency on any route that needs a logged-in user."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id = payload.get("sub")
        token_version = payload.get("ver", 0)
        session_id = payload.get("sid")
    except jwt.PyJWTError:
        raise unauthorized

    if not user_id or not ObjectId.is_valid(user_id):
        raise unauthorized

    db = get_db()
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user is None or user.get("token_version", 0) != token_version:
        raise unauthorized  # e.g. the password was changed after this token was made

    # The device's login session must still exist (it is deleted when that device is logged out).
    # Tokens made before sessions existed have no "sid"; they keep working until they expire.
    user["_session_id"] = None
    if session_id is not None:
        if not ObjectId.is_valid(session_id):
            raise unauthorized
        session = await db.auth_sessions.find_one({"_id": ObjectId(session_id), "user_id": user["_id"]})
        if session is None:
            raise unauthorized
        user["_session_id"] = session["_id"]
        now = datetime.now(timezone.utc)
        last_seen = session.get("last_seen_at")
        if last_seen is None or now - (last_seen if last_seen.tzinfo else last_seen.replace(tzinfo=timezone.utc)) > SEEN_EVERY:
            await db.auth_sessions.update_one({"_id": session["_id"]}, {"$set": {"last_seen_at": now}})
    return user
