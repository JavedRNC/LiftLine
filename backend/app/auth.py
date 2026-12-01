"""Password hashing, JWT, and the current_user / require() dependencies."""
import hashlib
import secrets
import string
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Gym, User

ALGORITHM = "HS256"

# ---------------------------------------------------------------- roles & permissions
ROLES = ("super_admin", "owner", "manager", "trainer", "front_desk", "member")
STAFF_ROLES = ("owner", "manager", "trainer", "front_desk")

ALL_GYM_PERMISSIONS = frozenset(
    {
        "members:view", "members:edit", "members:delete", "members:import",
        "plans:manage",
        "memberships:sell", "memberships:manage",  # manage = freeze / cancel / discount
        "payments:take", "payments:view", "payments:refund",
        "checkins:mark", "checkins:view",
        "dashboard:view", "reports:export",
        "reminders:send",
        "classes:manage", "classes:attend", "classes:book",
        "programs:manage",
        "leads:manage",
        "staff:manage", "staff:attendance", "payroll:manage",
        "settings:manage", "audit:view",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "super_admin": frozenset({"platform:manage"}),
    "owner": ALL_GYM_PERMISSIONS,
    "manager": ALL_GYM_PERMISSIONS - {"staff:manage", "payroll:manage", "settings:manage",
                                      "audit:view", "payments:refund"},
    "front_desk": frozenset(
        {"members:view", "members:edit", "memberships:sell", "payments:take",
         "checkins:mark", "checkins:view", "reminders:send", "classes:book", "leads:manage"}
    ),
    "trainer": frozenset(
        {"members:view", "checkins:view", "classes:attend", "programs:manage"}
    ),
    "member": frozenset(),
}


def effective_permissions(user: User) -> set[str]:
    perms = set(ROLE_PERMISSIONS.get(user.role, frozenset()))
    if user.role in STAFF_ROLES:  # extra grants only ever apply to staff, and only gym perms
        perms |= set(user.permissions or []) & ALL_GYM_PERMISSIONS
    return perms


# ---------------------------------------------------------------- passwords
def hash_password(password: str, temp: bool = False) -> str:
    s = get_settings()
    rounds = s.bcrypt_rounds_temp if temp else s.bcrypt_rounds_user
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=rounds)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


_dummy_hash: str | None = None


def dummy_verify(password: str) -> None:
    """Burn the same CPU as a real verify so nonexistent users leak no timing signal."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password(secrets.token_urlsafe(16))
    verify_password(password, _dummy_hash)


def generate_temp_password(length: int = 10) -> str:
    alphabet = string.ascii_letters + string.digits
    alphabet = "".join(c for c in alphabet if c not in "0OolI1")
    return "".join(secrets.choice(alphabet) for _ in range(length))


def password_stamp(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- tokens
def create_token(user: User) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "gym": user.gym_id,
        "role": user.role,
        "ps": password_stamp(user.password_hash),
        "iat": now,
        "exp": now + timedelta(minutes=s.access_token_minutes),
    }
    return jwt.encode(payload, s.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(
        token,
        get_settings().secret_key,
        algorithms=[ALGORITHM],  # pinned: blocks alg=none / algorithm confusion
        options={"require": ["sub", "exp", "ps"]},
    )


_bearer = HTTPBearer(auto_error=False)
_UNAUTH = HTTPException(
    status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"}
)


def current_user_allow_must_change(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Authenticated user, even if they still must change their password."""
    if creds is None:
        raise _UNAUTH
    try:
        payload = decode_token(creds.credentials)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise _UNAUTH
    user = db.get(User, user_id)
    if user is None or not user.active:
        raise _UNAUTH
    if payload["ps"] != password_stamp(user.password_hash):
        raise _UNAUTH  # password changed since this token was issued
    if user.gym_id is not None:
        gym = db.get(Gym, user.gym_id)
        if gym is None or gym.suspended:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Gym account is suspended")
    return user


def current_user(user: User = Depends(current_user_allow_must_change)) -> User:
    if user.must_change_password:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Password change required")
    return user


def require(*perms: str):
    """Dependency factory: caller must hold every listed permission."""

    def dep(user: User = Depends(current_user)) -> User:
        have = effective_permissions(user)
        if not set(perms) <= have:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        # gym permissions are meaningless without a tenant
        if any(not p.startswith("platform:") for p in perms) and user.gym_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        return user

    return dep


def require_role(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        return user

    return dep


def require_module(module: str):
    """Gate a feature behind the gym's SaaS plan modules (e.g. 'classes' is Pro-only)."""

    def dep(user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
        if user.gym_id is None:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        gym = db.get(Gym, user.gym_id)
        modules = set(gym.saas_plan.modules or []) if gym.saas_plan else set()
        if module not in modules:
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                                f"'{module}' is not included in this gym's plan")
        return user

    return dep
