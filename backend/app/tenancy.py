"""Multi-tenant row scoping. gym_id ALWAYS comes from the authenticated user, never the request."""
from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from .models import User


def scoped(model, user: User) -> Select:
    if user.gym_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    return select(model).where(model.gym_id == user.gym_id)


def get_scoped_or_404(db: Session, model, obj_id: int, user: User, *, for_update: bool = False):
    stmt = scoped(model, user).where(model.id == obj_id)
    if for_update:
        stmt = stmt.with_for_update()
    obj = db.scalar(stmt)
    if obj is None:  # same 404 whether it doesn't exist or belongs to another gym
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{model.__name__} not found")
    return obj
