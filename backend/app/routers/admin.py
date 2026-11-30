"""Super-admin: onboard and manage gyms."""
from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require
from ..db import get_db
from ..models import Gym, User
from ..schemas import GymCreate, GymCreated, GymOut, GymUpdate
from ..services import gyms as svc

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
