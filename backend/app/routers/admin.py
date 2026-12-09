"""Super-admin: onboard and manage gyms."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require
from ..db import get_db
from ..models import Gym, User
from ..schemas import GymCreate, GymCreated, GymOut, GymUpdate, PasswordResetOut
from ..services import gyms as svc
from ..services import passwords as pw_svc

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/gyms", response_model=list[GymOut])
def list_gyms(_: User = Depends(require("platform:manage")), db: Session = Depends(get_db)):
    return db.scalars(select(Gym).order_by(Gym.id)).all()


@router.post("/gyms", response_model=GymCreated, status_code=status.HTTP_201_CREATED)
def create_gym(body: GymCreate, request: Request,
               actor: User = Depends(require("platform:manage")), db: Session = Depends(get_db)):
    gym, owner, temp = svc.create_gym(db, request, actor, body)
    return GymCreated(gym=GymOut.model_validate(gym), owner_login_id=owner.login_id,
                      owner_temp_password=temp)


@router.patch("/gyms/{gym_id}", response_model=GymOut)
def update_gym(gym_id: int, body: GymUpdate, request: Request,
               actor: User = Depends(require("platform:manage")), db: Session = Depends(get_db)):
    return svc.update_gym(db, request, actor, gym_id, body)


@router.post("/gyms/{gym_id}/reset-owner-password", response_model=PasswordResetOut)
def reset_owner_password(gym_id: int, request: Request,
                         actor: User = Depends(require("platform:manage")), db: Session = Depends(get_db)):
    """When a gym owner forgets their password: a new temporary one, changed at next sign-in."""
    owner = db.scalar(select(User).where(User.gym_id == gym_id, User.role == "owner", User.active.is_(True))
                      .order_by(User.id))
    if owner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This gym has no active owner")
    temp = pw_svc.reset(db, request, actor, owner)
    return PasswordResetOut(login_id=owner.login_id, name=owner.name, temp_password=temp)
