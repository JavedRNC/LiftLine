from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ratelimit as rl
from ..audit import audit
from ..auth import (
    create_token,
    current_user_allow_must_change,
    dummy_verify,
    effective_permissions,
    hash_password,
    verify_password,
)
from ..db import get_db
from ..models import Gym, Member, User, utcnow
from ..schemas import LoginIn, MeOut, PasswordChangeIn, TokenOut

router = APIRouter(prefix="/auth", tags=["auth"])

INVALID = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
TOO_MANY = HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                         "Too many attempts, please try again later")
# DB lockout uses the same threshold/window as the per-account limiter, so a real account and a
# made-up one behave identically (both answer 429 after the same number of failures): no enumeration.
DB_LOCK_AFTER, DB_LOCK_MINUTES = rl.ACCT_LIMIT, rl.ACCT_WINDOW // 60


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:  # SQLite returns naive datetimes
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = rl.client_ip(request)
    gym_code = (body.gym_code or "").strip().lower()
    login_id = body.login_id.strip()
    acct = f"{gym_code}|{login_id.lower()}"

    # tier 1: all attempts per IP
    if rl.login_limiter.add(f"ip:{ip}", rl.IP_WINDOW) > rl.IP_LIMIT:
        raise TOO_MANY
    # tiers 2 & 3: failures per account+IP and per account
    if (rl.login_limiter.count(f"ai:{acct}|{ip}", rl.ACCT_IP_WINDOW) >= rl.ACCT_IP_LIMIT
            or rl.login_limiter.count(f"a:{acct}", rl.ACCT_WINDOW) >= rl.ACCT_LIMIT):
        raise TOO_MANY

    if gym_code:
        stmt = (select(User).join(Gym, Gym.id == User.gym_id)
                .where(Gym.code == gym_code, User.login_id == login_id))
    else:
        stmt = select(User).where(User.gym_id.is_(None), User.login_id == login_id)
    user = db.scalar(stmt)
    user_id = user.id if user else None
    stored_hash = user.password_hash if user else None
    locked = bool(user and user.locked_until and _aware(user.locked_until) > utcnow())
    # Release the DB connection before the slow bcrypt step (protects the pool at rush hour).
    db.rollback()

    if stored_hash is None:
        dummy_verify(body.password)
        ok = False
    else:
        ok = verify_password(body.password, stored_hash)

    if locked:
        raise TOO_MANY

    user = db.get(User, user_id) if user_id else None
    if not ok or user is None or not user.active:
        rl.login_limiter.add(f"ai:{acct}|{ip}", rl.ACCT_IP_WINDOW)
        rl.login_limiter.add(f"a:{acct}", rl.ACCT_WINDOW)
        if user is not None:
            user.failed_logins += 1
            if user.failed_logins >= DB_LOCK_AFTER:
                user.locked_until = utcnow() + timedelta(minutes=DB_LOCK_MINUTES)
                user.failed_logins = 0
                audit(db, request, user, "auth.locked", "user", user.id)
            db.commit()
        raise INVALID

    if user.gym_id is not None:
        gym = db.get(Gym, user.gym_id)
        if gym is None or gym.suspended:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Gym account is suspended")

    rl.login_limiter.clear(f"ai:{acct}|{ip}")
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    db.commit()
    return TokenOut(access_token=create_token(user), must_change_password=user.must_change_password,
                    role=user.role)


@router.post("/password", response_model=TokenOut)
def change_password(body: PasswordChangeIn, request: Request,
                    user: User = Depends(current_user_allow_must_change),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect")
    if body.new_password == body.current_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "New password must be different")
    user.password_hash = hash_password(body.new_password)  # new stamp -> old tokens die
    user.must_change_password = False
    audit(db, request, user, "auth.password_change", "user", user.id)
    db.commit()
    return TokenOut(access_token=create_token(user), must_change_password=False, role=user.role)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user_allow_must_change), db: Session = Depends(get_db)):
    member_id = None
    if user.role == "member":
        member_id = db.scalar(select(Member.id).where(Member.user_id == user.id))
    return MeOut(id=user.id, gym_id=user.gym_id, login_id=user.login_id, name=user.name,
                 role=user.role, must_change_password=user.must_change_password,
                 permissions=sorted(effective_permissions(user)), member_id=member_id)
