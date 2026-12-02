"""Platform: onboard gyms and staff."""
from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import (
    ALL_GYM_PERMISSIONS, ROLE_PERMISSIONS, effective_permissions, generate_temp_password,
    hash_password,
)
from ..models import Gym, SaaSPlan, User
from ..schemas import GymCreate, GymUpdate, StaffCreate


def _plan_by_code(db: Session, code: str) -> SaaSPlan:
    plan = db.scalar(select(SaaSPlan).where(SaaSPlan.code == code, SaaSPlan.active.is_(True)))
    if plan is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown SaaS plan '{code}'")
    return plan


def create_gym(db: Session, request: Request, actor: User, data: GymCreate) -> tuple[Gym, User, str]:
    if db.scalar(select(Gym.id).where(Gym.code == data.code)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Gym code already in use")
    plan = _plan_by_code(db, data.saas_plan_code)
    gym = Gym(code=data.code, name=data.name, phone=data.phone, address=data.address,
              timezone=data.timezone, saas_plan_id=plan.id)
    db.add(gym)
    db.flush()
    temp = generate_temp_password()
    owner = User(gym_id=gym.id, login_id=data.owner_login_id, name=data.owner_name,
                 password_hash=hash_password(temp, temp=True), role="owner",
                 must_change_password=True)
    db.add(owner)
    db.flush()
    audit(db, request, actor, "gym.create", "gym", gym.id,
          {"code": gym.code, "plan": plan.code, "owner": owner.login_id}, gym_id=gym.id)
    db.commit()
    return gym, owner, temp


def update_gym(db: Session, request: Request, actor: User, gym_id: int, data: GymUpdate) -> Gym:
    gym = db.get(Gym, gym_id)
    if gym is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gym not found")
    before = {"name": gym.name, "suspended": gym.suspended, "saas_plan_id": gym.saas_plan_id}
    if data.name is not None:
        gym.name = data.name
    if data.suspended is not None:
        gym.suspended = data.suspended
    if data.saas_plan_code is not None:
        gym.saas_plan_id = _plan_by_code(db, data.saas_plan_code).id
    after = {"name": gym.name, "suspended": gym.suspended, "saas_plan_id": gym.saas_plan_id}
    audit(db, request, actor, "gym.update", "gym", gym.id,
          {"before": before, "after": after}, gym_id=gym.id)
    db.commit()
    return gym


def create_staff(db: Session, request: Request, actor: User, data: StaffCreate) -> tuple[User, str]:
    bad = set(data.permissions) - ALL_GYM_PERMISSIONS
    if bad:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown permissions: {sorted(bad)}")
    # Nobody can create an account more powerful than themselves.
    mine = effective_permissions(actor)
    beyond = (set(data.permissions) | set(ROLE_PERMISSIONS[data.role])) - mine
    if beyond:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            f"You cannot grant permissions you don't have: {sorted(beyond)}")
    exists = db.scalar(select(User.id).where(User.gym_id == actor.gym_id,
                                             User.login_id == data.login_id))
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Login ID already in use in this gym")
    temp = generate_temp_password()
    user = User(gym_id=actor.gym_id, login_id=data.login_id, name=data.name, role=data.role,
                permissions=sorted(set(data.permissions)),
                password_hash=hash_password(temp, temp=True), must_change_password=True)
    db.add(user)
    db.flush()
    audit(db, request, actor, "staff.create", "user", user.id,
          {"role": user.role, "permissions": user.permissions})
    db.commit()
    return user, temp
