"""Phase 3: trainer assignments, workout & diet plans, body measurements. Pro module 'programs'.

Trainers can only manage programs of members assigned to them; owners/managers can manage all.
Members can read their own programs and log their own measurements.
"""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import current_user, effective_permissions, require, require_module
from ..db import get_db
from ..models import (
    BodyMeasurement, DietPlan, Member, TrainerAssignment, User, WorkoutPlan, WorkoutPlanItem,
)
from ..schemas import MemberOut
from ..schemas_ops import (
    AssignIn, AssignOut, DietPlanIn, DietPlanOut, MeasurementIn, MeasurementOut, WorkoutPlanIn,
    WorkoutPlanOut,
)
from ..services.common import gym_of, gym_today
from ..tenancy import get_scoped_or_404, scoped

router = APIRouter(tags=["programs"], dependencies=[Depends(require_module("programs"))])


def _is_assigned(db: Session, trainer: User, member_id: int) -> bool:
    return db.scalar(select(TrainerAssignment.id).where(
        TrainerAssignment.trainer_id == trainer.id, TrainerAssignment.member_id == member_id,
        TrainerAssignment.active.is_(True))) is not None


def _editable_member(db: Session, user: User, member_id: int) -> Member:
    """Member whose programs `user` may change."""
    perms = effective_permissions(user)
    if "programs:manage" not in perms:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    member = get_scoped_or_404(db, Member, member_id, user)
    if user.role == "trainer" and not _is_assigned(db, user, member.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This member is not assigned to you")
    return member


def _readable_member(db: Session, user: User, member_id: int) -> Member:
    member = get_scoped_or_404(db, Member, member_id, user)
    if user.role == "member":
        if member.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found")
        return member
    if user.role == "trainer" and not _is_assigned(db, user, member.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This member is not assigned to you")
    if not effective_permissions(user) & {"members:view", "programs:manage"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    return member


def _me(db: Session, user: User) -> Member:
    me = db.scalar(scoped(Member, user).where(Member.user_id == user.id))
    if me is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No member profile for this login")
    return me


# ---------------------------------------------------------------- assignments
@router.post("/trainer-assignments", response_model=AssignOut, status_code=201)
def assign(body: AssignIn, request: Request, user: User = Depends(require("members:edit")),
           db: Session = Depends(get_db)):
    member = get_scoped_or_404(db, Member, body.member_id, user)
    trainer = db.get(User, body.trainer_id)
    if trainer is None or trainer.gym_id != user.gym_id or trainer.role != "trainer" or not trainer.active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "trainer_id is not a trainer in this gym")
    today = gym_today(gym_of(db, user))
    for old in db.scalars(select(TrainerAssignment).where(TrainerAssignment.member_id == member.id,
                                                          TrainerAssignment.active.is_(True))):
        old.active = False
        old.end_date = today
    a = TrainerAssignment(gym_id=user.gym_id, member_id=member.id, trainer_id=trainer.id,
                          start_date=body.start_date or today)
    db.add(a)
    db.flush()
    audit(db, request, user, "trainer.assign", "member", member.id, {"trainer_id": trainer.id})
    db.commit()
    return a


@router.get("/trainers/me/members", response_model=list[MemberOut])
def my_trainees(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "trainer":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Trainers only")
    return db.scalars(scoped(Member, user).join(TrainerAssignment, TrainerAssignment.member_id == Member.id)
                      .where(TrainerAssignment.trainer_id == user.id, TrainerAssignment.active.is_(True),
                             Member.active.is_(True)).order_by(Member.name)).all()


# ---------------------------------------------------------------- workout plans
def _set_items(wp: WorkoutPlan, items) -> None:
    wp.items.clear()
    for i, it in enumerate(items):
        wp.items.append(WorkoutPlanItem(position=i, **it.model_dump()))


@router.post("/members/{member_id}/workout-plans", response_model=WorkoutPlanOut, status_code=201)
def create_workout(member_id: int, body: WorkoutPlanIn, request: Request,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = _editable_member(db, user, member_id)
    wp = WorkoutPlan(gym_id=user.gym_id, member_id=member.id, created_by=user.id,
                     title=body.title, notes=body.notes)
    _set_items(wp, body.items)
    db.add(wp)
    db.flush()
    audit(db, request, user, "workout.create", "member", member.id, {"plan_id": wp.id})
    db.commit()
    return wp


@router.put("/workout-plans/{plan_id}", response_model=WorkoutPlanOut)
def update_workout(plan_id: int, body: WorkoutPlanIn, request: Request,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    wp = get_scoped_or_404(db, WorkoutPlan, plan_id, user)
    _editable_member(db, user, wp.member_id)
    wp.title, wp.notes = body.title, body.notes
    _set_items(wp, body.items)
    audit(db, request, user, "workout.update", "member", wp.member_id, {"plan_id": wp.id})
    db.commit()
    return wp


@router.delete("/workout-plans/{plan_id}", status_code=204)
def archive_workout(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    wp = get_scoped_or_404(db, WorkoutPlan, plan_id, user)
    _editable_member(db, user, wp.member_id)
    wp.active = False
    db.commit()


@router.get("/members/{member_id}/workout-plans", response_model=list[WorkoutPlanOut])
def list_workouts(member_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = _readable_member(db, user, member_id)
    return db.scalars(scoped(WorkoutPlan, user).where(WorkoutPlan.member_id == member.id,
                                                      WorkoutPlan.active.is_(True))
                      .order_by(WorkoutPlan.id.desc())).all()


# ---------------------------------------------------------------- diet plans
@router.post("/members/{member_id}/diet-plans", response_model=DietPlanOut, status_code=201)
def create_diet(member_id: int, body: DietPlanIn, request: Request,
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = _editable_member(db, user, member_id)
    dp = DietPlan(gym_id=user.gym_id, member_id=member.id, created_by=user.id, title=body.title,
                  meals=[m.model_dump() for m in body.meals], notes=body.notes)
    db.add(dp)
    db.flush()
    audit(db, request, user, "diet.create", "member", member.id, {"plan_id": dp.id})
    db.commit()
    return dp


@router.put("/diet-plans/{plan_id}", response_model=DietPlanOut)
def update_diet(plan_id: int, body: DietPlanIn, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    dp = get_scoped_or_404(db, DietPlan, plan_id, user)
    _editable_member(db, user, dp.member_id)
    dp.title, dp.notes, dp.meals = body.title, body.notes, [m.model_dump() for m in body.meals]
    db.commit()
    return dp


@router.delete("/diet-plans/{plan_id}", status_code=204)
def archive_diet(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    dp = get_scoped_or_404(db, DietPlan, plan_id, user)
    _editable_member(db, user, dp.member_id)
    dp.active = False
    db.commit()


@router.get("/members/{member_id}/diet-plans", response_model=list[DietPlanOut])
def list_diets(member_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = _readable_member(db, user, member_id)
    return db.scalars(scoped(DietPlan, user).where(DietPlan.member_id == member.id,
                                                   DietPlan.active.is_(True))
                      .order_by(DietPlan.id.desc())).all()


# ---------------------------------------------------------------- measurements
def _add_measurement(db: Session, user: User, member: Member, body: MeasurementIn) -> BodyMeasurement:
    data = body.model_dump()
    data["measured_on"] = data["measured_on"] or gym_today(gym_of(db, user))
    if all(v is None for k, v in data.items() if k != "measured_on"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Enter at least one measurement")
    m = BodyMeasurement(gym_id=user.gym_id, member_id=member.id, recorded_by=user.id, **data)
    db.add(m)
    db.commit()
    return m


@router.post("/members/{member_id}/measurements", response_model=MeasurementOut, status_code=201)
def add_measurement(member_id: int, body: MeasurementIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    return _add_measurement(db, user, _editable_member(db, user, member_id), body)


@router.get("/members/{member_id}/measurements", response_model=list[MeasurementOut])
def list_measurements(member_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = _readable_member(db, user, member_id)
    return db.scalars(scoped(BodyMeasurement, user).where(BodyMeasurement.member_id == member.id)
                      .order_by(BodyMeasurement.measured_on, BodyMeasurement.id)).all()


# ---------------------------------------------------------------- member self-service
@router.get("/me/workout-plans", response_model=list[WorkoutPlanOut])
def my_workouts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_workouts(_me(db, user).id, user, db)


@router.get("/me/diet-plans", response_model=list[DietPlanOut])
def my_diets(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_diets(_me(db, user).id, user, db)


@router.get("/me/measurements", response_model=list[MeasurementOut])
def my_measurements(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list_measurements(_me(db, user).id, user, db)


@router.post("/me/measurements", response_model=MeasurementOut, status_code=201)
def log_my_measurement(body: MeasurementIn, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    return _add_measurement(db, user, _me(db, user), body)
