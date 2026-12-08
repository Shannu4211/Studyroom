from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from app.core import ratelimit
from app.core.database import get_db
from app.core.sessions import create_session
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.core.user_data import PRIVATE_COLLECTIONS, USER_COLLECTIONS
from app.schemas.user import MAX_PASSWORD, DeleteAccount, PasswordChange, Token, UserCreate, UserOut, UserUpdate, user_to_out

router = APIRouter(prefix="/api/auth", tags=["auth"])

WRONG_LOGIN = "Wrong email or password"


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, request: Request):
    ip_key = ratelimit.client_ip(request)
    if wait := ratelimit.register_by_ip.retry_after(ip_key):
        raise ratelimit.too_many(wait)
    ratelimit.register_by_ip.hit(ip_key)

    doc = {
        "name": data.name,
        "email": data.email.lower(),
        "password_hash": hash_password(data.password),
        "target_exam": data.target_exam,
        "token_version": 0,
        "created_at": datetime.now(timezone.utc),
    }
    try:
        result = await get_db().users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email is already registered")
    doc["_id"] = result.inserted_id
    return user_to_out(doc)


@router.post("/login", response_model=Token)
async def login(request: Request, form: OAuth2PasswordRequestForm = Depends()):
    # OAuth2 form uses the field name "username" — we put the email in it.
    email = form.username.strip().lower()
    if len(email) > 254 or len(form.password) > MAX_PASSWORD:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, WRONG_LOGIN)

    # Only FAILED attempts are counted, per email and per IP address.
    email_key, ip_key = email, ratelimit.client_ip(request)
    wait = max(ratelimit.login_by_email.retry_after(email_key), ratelimit.login_by_ip.retry_after(ip_key))
    if wait:
        raise ratelimit.too_many(wait)

    user = await get_db().users.find_one({"email": email})
    if not user or not verify_password(form.password, user["password_hash"]):
        ratelimit.login_by_email.hit(email_key)
        ratelimit.login_by_ip.hit(ip_key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, WRONG_LOGIN)

    ratelimit.login_by_email.reset(email_key)
    session_id = await create_session(get_db(), user["_id"], request.headers.get("user-agent", ""))
    return Token(access_token=create_access_token(str(user["_id"]), user.get("token_version", 0), session_id))


@router.get("/me", response_model=UserOut)
async def me(user: dict = Depends(get_current_user)):
    return user_to_out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(data: UserUpdate, user: dict = Depends(get_current_user)):
    """Edit your name, target exam and daily study goal."""
    sent = data.model_dump(exclude_unset=True)
    changes = {}
    if sent.get("name") is not None:  # a name can't be cleared
        changes["name"] = sent["name"]
    if "target_exam" in sent:
        changes["target_exam"] = sent["target_exam"]
    if sent.get("daily_goal_minutes") is not None:
        changes["daily_goal_minutes"] = sent["daily_goal_minutes"]
    if changes:
        await get_db().users.update_one({"_id": user["_id"]}, {"$set": changes})
        user.update(changes)
    return user_to_out(user)


@router.post("/change-password", response_model=Token)
async def change_password(data: PasswordChange, user: dict = Depends(get_current_user)):
    """Change your password. Every other device is logged out; you get a fresh token back."""
    key = str(user["_id"])
    if wait := ratelimit.password_by_user.retry_after(key):
        raise ratelimit.too_many(wait)
    if not verify_password(data.current_password, user["password_hash"]):
        ratelimit.password_by_user.hit(key)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your current password is not correct")
    if data.new_password == data.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The new password must be different from the current one")

    ratelimit.password_by_user.reset(key)
    db = get_db()
    version = user.get("token_version", 0) + 1
    await db.users.update_one(
        {"_id": user["_id"]}, {"$set": {"password_hash": hash_password(data.new_password), "token_version": version}}
    )
    # Every other device is logged out; this one keeps its session (or gets one, for an old token).
    current = user.get("_session_id")
    await db.auth_sessions.delete_many({"user_id": user["_id"], "_id": {"$ne": current}})
    if current is None:
        current = await create_session(db, user["_id"], "")
    return Token(access_token=create_access_token(key, version, current))


@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(data: DeleteAccount, user: dict = Depends(get_current_user)):
    """Delete the account and EVERYTHING in it. Needs the password and the word DELETE. Can't be undone."""
    key = str(user["_id"])
    if wait := ratelimit.password_by_user.retry_after(key):
        raise ratelimit.too_many(wait)
    if data.confirm.strip() != "DELETE":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Type DELETE to confirm")
    if not verify_password(data.password, user["password_hash"]):
        ratelimit.password_by_user.hit(key)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Your password is not correct")

    db = get_db()
    for name in USER_COLLECTIONS + PRIVATE_COLLECTIONS:
        await getattr(db, name).delete_many({"user_id": user["_id"]})
    await db.users.delete_one({"_id": user["_id"]})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
