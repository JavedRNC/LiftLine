"""Gym-scoped resources: staff, plans, members, memberships, payments, check-ins, dashboard, me."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import current_user, effective_permissions, require
from ..db import get_db
from ..models import CheckIn, Member, Membership, MembershipPlan, Payment, User
from ..schemas import (
    CheckInIn, CheckInOut, DashboardOut, MemberCreate, MemberCreated, MemberDetail, MemberOut,
    MembershipOut, MembershipSell, MemberUpdate, Page, PaymentIn, PaymentOut, PlanIn, PlanOut,
    PasswordResetOut, StaffCreate, StaffCreated, StaffOut,
)
from ..services import checkins as checkin_svc
from ..services import dashboard as dash_svc
from ..services import gyms as gym_svc
from ..services import members as member_svc
from ..services import memberships as ms_svc
from ..services import passwords as pw_svc
from ..services import payments as pay_svc
from ..services.common import gym_of, gym_today
from ..tenancy import get_scoped_or_404, scoped

router = APIRouter(tags=["gym"])


# ---------------------------------------------------------------- staff
@router.get("/staff", response_model=list[StaffOut])
def list_staff(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Owners (staff:manage) and anyone who marks staff attendance can see the team list."""
    if not effective_permissions(user) & {"staff:manage", "staff:attendance"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    return db.scalars(scoped(User, user).where(User.role != "member").order_by(User.id)).all()


@router.post("/staff", response_model=StaffCreated, status_code=201)
def create_staff(body: StaffCreate, request: Request,
                 user: User = Depends(require("staff:manage")), db: Session = Depends(get_db)):
    staff, temp = gym_svc.create_staff(db, request, user, body)
    return StaffCreated(staff=StaffOut.model_validate(staff), temp_password=temp)


class StaffActiveIn(BaseModel):
    active: bool


@router.put("/staff/{staff_id}/active", response_model=StaffOut)
def set_staff_active(staff_id: int, body: StaffActiveIn, request: Request,
                     user: User = Depends(require("staff:manage")), db: Session = Depends(get_db)):
    """Remove (or restore) a staff member's access, e.g. when they leave. Takes effect at once:
    every request checks the account is active. History stays attached to their name."""
    target = get_scoped_or_404(db, User, staff_id, user)
    if target.role == "member":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    if target.id == user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You can't remove your own access")
    if target.role == "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "An owner's access can't be removed here")
    target.active = body.active
    if body.active:
        target.failed_logins = 0
        target.locked_until = None
    audit(db, request, user, "staff.activate" if body.active else "staff.deactivate", "user", target.id,
          {"login_id": target.login_id})
    db.commit()
    db.refresh(target)
    return target


@router.post("/staff/{staff_id}/reset-password", response_model=PasswordResetOut)
def reset_staff_password(staff_id: int, request: Request,
                         user: User = Depends(require("staff:manage")), db: Session = Depends(get_db)):
    target = get_scoped_or_404(db, User, staff_id, user)
    if target.role == "member":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    pw_svc.check_gym_reset(user, target)
    temp = pw_svc.reset(db, request, user, target)
    return PasswordResetOut(login_id=target.login_id, name=target.name, temp_password=temp)


@router.post("/members/{member_id}/reset-password", response_model=PasswordResetOut)
def reset_member_password(member_id: int, request: Request,
                          user: User = Depends(require("staff:manage")), db: Session = Depends(get_db)):
    member = get_scoped_or_404(db, Member, member_id, user)
    target = db.get(User, member.user_id) if member.user_id else None
    if target is None or not target.active or member.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This member has no app login")
    pw_svc.check_gym_reset(user, target)
    temp = pw_svc.reset(db, request, user, target)
    return PasswordResetOut(login_id=target.login_id, name=member.name, temp_password=temp)


# ---------------------------------------------------------------- plans
@router.get("/plans", response_model=list[PlanOut])
def list_plans(include_inactive: bool = False, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    stmt = scoped(MembershipPlan, user)
    if not include_inactive:
        stmt = stmt.where(MembershipPlan.active.is_(True))
    return db.scalars(stmt.order_by(MembershipPlan.duration_days)).all()


@router.post("/plans", response_model=PlanOut, status_code=201)
def create_plan(body: PlanIn, request: Request, user: User = Depends(require("plans:manage")),
                db: Session = Depends(get_db)):
    plan = MembershipPlan(gym_id=user.gym_id, **body.model_dump())
    db.add(plan)
    db.flush()
    audit(db, request, user, "plan.create", "plan", plan.id, body.model_dump())
    db.commit()
    return plan


@router.put("/plans/{plan_id}", response_model=PlanOut)
def update_plan(plan_id: int, body: PlanIn, request: Request,
                user: User = Depends(require("plans:manage")), db: Session = Depends(get_db)):
    plan = get_scoped_or_404(db, MembershipPlan, plan_id, user)
    before = PlanOut.model_validate(plan).model_dump()
    for k, v in body.model_dump().items():
        setattr(plan, k, v)
    audit(db, request, user, "plan.update", "plan", plan.id,
          {"before": before, "after": body.model_dump()})
    db.commit()
    return plan


@router.delete("/plans/{plan_id}", status_code=204)
def deactivate_plan(plan_id: int, request: Request, user: User = Depends(require("plans:manage")),
                    db: Session = Depends(get_db)):
    plan = get_scoped_or_404(db, MembershipPlan, plan_id, user)
    plan.active = False  # soft delete: existing memberships keep referencing it
    audit(db, request, user, "plan.deactivate", "plan", plan.id)
    db.commit()


# ---------------------------------------------------------------- members
@router.get("/members", response_model=Page[MemberOut])
def list_members(q: str | None = Query(default=None, max_length=80),
                 include_inactive: bool = False, page: int = Query(1, ge=1),
                 page_size: int = Query(25, ge=1, le=100),
                 user: User = Depends(require("members:view")), db: Session = Depends(get_db)):
    items, total = member_svc.list_members(db, user, q, include_inactive, page, page_size)
    return Page[MemberOut](items=items, total=total, page=page, page_size=page_size)


@router.post("/members", response_model=MemberCreated, status_code=201)
def create_member(body: MemberCreate, request: Request,
                  user: User = Depends(require("members:edit")), db: Session = Depends(get_db)):
    member, login_id, temp = member_svc.create_member(db, request, user, body)
    return MemberCreated(member=MemberOut.model_validate(member), login_id=login_id,
                         temp_password=temp)


def _detail(db: Session, user: User, member: Member) -> MemberDetail:
    cur = member_svc.current_membership(db, member, gym_today(gym_of(db, user)))
    out = MemberDetail.model_validate(member)
    out.current_membership = MembershipOut.model_validate(cur) if cur else None
    return out


@router.get("/members/me", response_model=MemberDetail)
def my_profile(user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = db.scalar(scoped(Member, user).where(Member.user_id == user.id))
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No member profile for this login")
    return _detail(db, user, member)


@router.get("/members/{member_id}", response_model=MemberDetail)
def get_member(member_id: int, user: User = Depends(require("members:view")),
               db: Session = Depends(get_db)):
    return _detail(db, user, get_scoped_or_404(db, Member, member_id, user))


@router.put("/members/{member_id}", response_model=MemberOut)
def update_member(member_id: int, body: MemberUpdate, request: Request,
                  user: User = Depends(require("members:edit")), db: Session = Depends(get_db)):
    return member_svc.update_member(db, request, user, member_id, body)


@router.delete("/members/{member_id}", status_code=204)
def delete_member(member_id: int, request: Request,
                  user: User = Depends(require("members:delete")), db: Session = Depends(get_db)):
    member_svc.soft_delete_member(db, request, user, member_id)


# ---------------------------------------------------------------- memberships
@router.post("/memberships", response_model=MembershipOut, status_code=201)
def sell_membership(body: MembershipSell, request: Request,
                    user: User = Depends(require("memberships:sell")),
                    db: Session = Depends(get_db)):
    if body.discount_paise and "memberships:manage" not in effective_permissions(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed to give discounts")
    return ms_svc.sell(db, request, user, body.member_id, body.plan_id, body.start_date,
                       body.discount_paise, body.note)


@router.get("/members/{member_id}/memberships", response_model=list[MembershipOut])
def member_memberships(member_id: int, user: User = Depends(require("members:view")),
                       db: Session = Depends(get_db)):
    get_scoped_or_404(db, Member, member_id, user)
    return db.scalars(scoped(Membership, user).where(Membership.member_id == member_id)
                      .order_by(Membership.start_date.desc())).all()


# ---------------------------------------------------------------- payments
@router.post("/payments", response_model=PaymentOut, status_code=201)
def take_payment(body: PaymentIn, request: Request,
                 user: User = Depends(require("payments:take")), db: Session = Depends(get_db)):
    return pay_svc.take_offline_payment(db, request, user, body)


@router.get("/payments", response_model=list[PaymentOut])
def list_payments(member_id: int | None = None, limit: int = Query(50, ge=1, le=200),
                  user: User = Depends(require("payments:view")), db: Session = Depends(get_db)):
    stmt = scoped(Payment, user)
    if member_id is not None:
        stmt = stmt.where(Payment.member_id == member_id)
    return db.scalars(stmt.order_by(Payment.id.desc()).limit(limit)).all()


# ---------------------------------------------------------------- check-ins
@router.post("/checkins", response_model=CheckInOut, status_code=201)
def create_checkin(body: CheckInIn, request: Request,
                   user: User = Depends(require("checkins:mark")), db: Session = Depends(get_db)):
    return checkin_svc.check_in(db, request, user, body)


@router.get("/checkins/today", response_model=list[CheckInOut])
def todays_checkins(user: User = Depends(require("checkins:view")),
                    db: Session = Depends(get_db)):
    today = gym_today(gym_of(db, user))
    return db.scalars(scoped(CheckIn, user).where(CheckIn.day == today)
                      .order_by(CheckIn.at.desc())).all()


@router.get("/me/checkins", response_model=list[CheckInOut])
def my_checkins(user: User = Depends(current_user), db: Session = Depends(get_db)):
    member_id = db.scalar(select(Member.id).where(Member.gym_id == user.gym_id,
                                                  Member.user_id == user.id))
    if member_id is None:
        return []
    return db.scalars(scoped(CheckIn, user).where(CheckIn.member_id == member_id)
                      .order_by(CheckIn.at.desc()).limit(100)).all()


# ---------------------------------------------------------------- dashboard
@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: User = Depends(require("dashboard:view")), db: Session = Depends(get_db)):
    return dash_svc.build(db, user)
