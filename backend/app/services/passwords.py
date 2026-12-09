"""Password resets: the owner resets staff and members; the platform admin resets owners.

A reset sets a fresh temporary password and forces a change at next sign-in. Because tokens carry
a stamp of the password hash, every existing session of that person stops working at once.
"""
from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import generate_temp_password, hash_password
from ..models import User


def reset(db: Session, request: Request, actor: User, target: User) -> str:
    temp = generate_temp_password()
    target.password_hash = hash_password(temp, temp=True)
    target.must_change_password = True
    target.failed_logins = 0
    target.locked_until = None
    audit(db, request, actor, "password.reset", "user", target.id, {"login_id": target.login_id, "role": target.role},
          gym_id=target.gym_id)  # logged in the gym's activity log, also when the platform admin does it
    db.commit()
    return temp


def check_gym_reset(actor: User, target: User) -> None:
    """Rules inside a gym: you can't reset yourself (use Change password) or another owner."""
    if target.id == actor.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Use Change password for your own account")
    if target.role in ("owner", "super_admin"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "An owner's password is reset by the LiftLine admin")
