"""Devices you are logged in on (update #16): see them, log one out, or log out all the others."""
from datetime import datetime

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.core.database import get_db
from app.core.objectid import get_owned
from app.core.security import create_access_token, get_current_user
from app.core.sessions import create_session, device_label
from app.core.timeutil import as_utc
from app.schemas.user import Token

router = APIRouter(prefix="/api/auth", tags=["devices"])


class DeviceOut(BaseModel):
    id: str
    device: str  # e.g. "Chrome on Android"
    created_at: datetime  # when you logged in there
    last_seen_at: datetime  # roughly when it was last used (updated every ~10 minutes)
    current: bool  # the device you are using right now


@router.get("/sessions", response_model=list[DeviceOut])
async def list_sessions(user: dict = Depends(get_current_user)):
    rows = await get_db().auth_sessions.find({"user_id": user["_id"]}).sort("last_seen_at", -1).to_list(100)
    return [
        DeviceOut(
            id=str(r["_id"]),
            device=device_label(r.get("user_agent", "")),
            created_at=as_utc(r["created_at"]),
            last_seen_at=as_utc(r.get("last_seen_at") or r["created_at"]),
            current=r["_id"] == user.get("_session_id"),
        )
        for r in rows
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def log_out_device(session_id: str, user: dict = Depends(get_current_user)):
    """Log one device out (its next request is refused)."""
    db = get_db()
    session = await get_owned(db.auth_sessions, session_id, user, "Device")
    await db.auth_sessions.delete_one({"_id": session["_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def log_out(user: dict = Depends(get_current_user)):
    """Log out this device (the token can't be used again, even if someone copied it)."""
    if user.get("_session_id") is not None:
        await get_db().auth_sessions.delete_one({"_id": user["_session_id"], "user_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout-others", response_model=Token)
async def log_out_other_devices(user: dict = Depends(get_current_user)):
    """Log out every other device. Also ends old logins made before devices were tracked
    (by raising token_version); this device gets a fresh token and stays logged in."""
    db = get_db()
    current = user.get("_session_id")
    await db.auth_sessions.delete_many({"user_id": user["_id"], "_id": {"$ne": current}})
    if current is None:
        current = await create_session(db, user["_id"], "")
    version = user.get("token_version", 0) + 1
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"token_version": version}})
    return Token(access_token=create_access_token(str(user["_id"]), version, current))
