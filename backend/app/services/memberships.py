"""Membership state machine: pending_payment -> active -> expired | frozen | cancelled."""
from datetime import date, timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Gym, Member, Membership, MembershipPlan, MembershipStatus as S, User
from ..tenancy import get_scoped_or_404
from .common import gym_today

LIVE = (S.PENDING, S.ACTIVE, S.FROZEN)

TRANSITIONS = {
    S.PENDING: {S.ACTIVE, S.CANCELLED, S.EXPIRED},
    S.ACTIVE: {S.EXPIRED, S.FROZEN, S.CANCELLED, S.PENDING},  # -> pending only via full refund
    S.FROZEN: {S.ACTIVE, S.EXPIRED, S.CANCELLED, S.PENDING},
    S.EXPIRED: set(),
    S.CANCELLED: set(),
}


def transition(m: Membership, to: str) -> None:
    if to == m.status:
        return
    if to not in TRANSITIONS[m.status]:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot move membership {m.status} -> {to}")
    m.status = to


def create_membership(db: Session, gym: Gym, member: Member, plan: MembershipPlan, *,
                      start_date: date | None = None, discount_paise: int = 0,
                      note: str | None = None, charge_joining_fee: bool = True,
                      allow_existing_pending: bool = False) -> Membership:
    """Core sell logic, shared by staff sales, imports and self-service renewal links."""
    if not member.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Member is inactive")
    if not plan.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Plan is not on sale")

    live = db.scalars(select(Membership).where(Membership.member_id == member.id,
                                               Membership.status.in_(LIVE))).all()
    pending = [m for m in live if m.status == S.PENDING]
    if pending:
        if allow_existing_pending and pending[0].membership_plan_id == plan.id:
            return pending[0]
        raise HTTPException(status.HTTP_409_CONFLICT, "Member already has an unpaid membership")

    today = gym_today(gym)
    latest_end = max((m.end_date for m in live), default=None)
    if start_date is None:
        start = max(today, latest_end + timedelta(days=1)) if latest_end else today
    else:
        start = start_date
    end = start + timedelta(days=plan.duration_days - 1)  # end_date is inclusive

    for m in live:
        if start <= m.end_date and m.start_date <= end:
            raise HTTPException(status.HTTP_409_CONFLICT, "Overlaps an existing membership")

    first_ever = db.scalar(select(Membership.id).where(Membership.member_id == member.id)) is None
    gross = plan.price_paise + (plan.joining_fee_paise if (first_ever and charge_joining_fee) else 0)
    if discount_paise > gross:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Discount is more than the price")
    due = gross - discount_paise

    if member.bonus_days:  # referral days earned while the member had no live plan
        end = end + timedelta(days=member.bonus_days)
        note = f"{note + ' | ' if note else ''}includes {member.bonus_days} referral bonus days"
        member.bonus_days = 0
    ms = Membership(gym_id=gym.id, member_id=member.id, membership_plan_id=plan.id,
                    start_date=start, end_date=end,
                    status=S.ACTIVE if due == 0 else S.PENDING,  # complimentary = active now
                    amount_due_paise=due, discount_paise=discount_paise, note=note)
    db.add(ms)
    db.flush()
    return ms


def sell(db: Session, request: Request, actor: User, member_id: int, plan_id: int,
         start_date: date | None, discount_paise: int, note: str | None) -> Membership:
    member = get_scoped_or_404(db, Member, member_id, actor)
    plan = get_scoped_or_404(db, MembershipPlan, plan_id, actor)
    gym = db.get(Gym, actor.gym_id)
    ms = create_membership(db, gym, member, plan, start_date=start_date,
                           discount_paise=discount_paise, note=note)
    audit(db, request, actor, "membership.sell", "membership", ms.id,
          {"member_id": member.id, "plan": plan.name, "start": str(ms.start_date),
           "end": str(ms.end_date), "due_paise": ms.amount_due_paise,
           "discount_paise": discount_paise})
    db.commit()
    return ms


def freeze(db: Session, request: Request, actor: User, ms_id: int, days: int,
           from_date: date | None) -> Membership:
    ms = get_scoped_or_404(db, Membership, ms_id, actor, for_update=True)
    if ms.status != S.ACTIVE:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only an active membership can be frozen")
    if ms.frozen_from is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Membership already has a freeze")
    plan = db.get(MembershipPlan, ms.membership_plan_id)
    left = plan.max_freeze_days - ms.freeze_days_used
    if days > left:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Only {max(left, 0)} freeze day(s) allowed on this plan")
    today = gym_today(gym_of_actor(db, actor))
    start = from_date or today
    if start < today or start > ms.end_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Freeze must start between today and the end date")
    ms.frozen_from = start
    ms.frozen_until = start + timedelta(days=days - 1)
    ms.end_date = ms.end_date + timedelta(days=days)
    ms.freeze_days_used += days
    if start == today:
        transition(ms, S.FROZEN)
    audit(db, request, actor, "membership.freeze", "membership", ms.id,
          {"from": str(start), "days": days, "new_end": str(ms.end_date)})
    db.commit()
    return ms


def unfreeze(db: Session, request: Request, actor: User, ms_id: int) -> Membership:
    ms = get_scoped_or_404(db, Membership, ms_id, actor, for_update=True)
    if ms.frozen_from is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Membership is not frozen")
    today = gym_today(gym_of_actor(db, actor))
    if today > ms.frozen_until:
        raise HTTPException(status.HTTP_409_CONFLICT, "Freeze already finished")
    unused = (ms.frozen_until - max(today, ms.frozen_from)).days + 1
    ms.end_date -= timedelta(days=unused)
    ms.freeze_days_used -= unused
    ms.frozen_from = ms.frozen_until = None
    if ms.status == S.FROZEN:
        transition(ms, S.ACTIVE)
    audit(db, request, actor, "membership.unfreeze", "membership", ms.id,
          {"days_returned": unused, "new_end": str(ms.end_date)})
    db.commit()
    return ms


def cancel(db: Session, request: Request, actor: User, ms_id: int, reason: str) -> Membership:
    """memberships:manage can cancel anything; memberships:sell can cancel an UNPAID sale
    (a mistake at the desk, or an abandoned renewal) so it stops blocking new sales."""
    from ..auth import effective_permissions
    ms = get_scoped_or_404(db, Membership, ms_id, actor, for_update=True)
    perms = effective_permissions(actor)
    unpaid_sale = ms.status == S.PENDING and ms.paid_paise == 0
    if "memberships:manage" not in perms and not (unpaid_sale and "memberships:sell" in perms):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    before = ms.status
    transition(ms, S.CANCELLED)
    ms.note = f"{ms.note + ' | ' if ms.note else ''}Cancelled: {reason}"
    audit(db, request, actor, "membership.cancel", "membership", ms.id,
          {"from": before, "reason": reason, "paid_paise": ms.paid_paise})
    db.commit()
    return ms


def gym_of_actor(db: Session, actor: User) -> Gym:
    return db.get(Gym, actor.gym_id)


def is_frozen_on(ms: Membership, day: date) -> bool:
    return bool(ms.frozen_from and ms.frozen_from <= day <= ms.frozen_until)
