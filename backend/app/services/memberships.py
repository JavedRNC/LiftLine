"""Membership state machine: pending_payment -> active -> expired | frozen | cancelled."""
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Member, Membership, MembershipPlan, MembershipStatus as S, User
from ..schemas import MembershipSell
from ..tenancy import get_scoped_or_404
from .common import gym_of, gym_today

LIVE = (S.PENDING, S.ACTIVE, S.FROZEN)

TRANSITIONS = {
    S.PENDING: {S.ACTIVE, S.CANCELLED},
    S.ACTIVE: {S.EXPIRED, S.FROZEN, S.CANCELLED},
    S.FROZEN: {S.ACTIVE, S.CANCELLED},
    S.EXPIRED: set(),
    S.CANCELLED: set(),
}


def transition(m: Membership, to: str) -> None:
    if to not in TRANSITIONS[m.status]:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot move membership {m.status} -> {to}")
    m.status = to


def sell(db: Session, request: Request, actor: User, data: MembershipSell) -> Membership:
    member = get_scoped_or_404(db, Member, data.member_id, actor)
    if not member.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Member is inactive")
    plan = get_scoped_or_404(db, MembershipPlan, data.plan_id, actor)
    if not plan.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Plan is not on sale")

    live = db.scalars(select(Membership).where(Membership.member_id == member.id,
                                               Membership.status.in_(LIVE))).all()
    if any(m.status == S.PENDING for m in live):
        raise HTTPException(status.HTTP_409_CONFLICT, "Member already has an unpaid membership")

    today = gym_today(gym_of(db, actor))
    latest_end = max((m.end_date for m in live), default=None)
    if data.start_date is None:
        start = max(today, latest_end + timedelta(days=1)) if latest_end else today
    else:
        start = data.start_date
    end = start + timedelta(days=plan.duration_days - 1)  # end_date is inclusive

    for m in live:
        if start <= m.end_date and m.start_date <= end:
            raise HTTPException(status.HTTP_409_CONFLICT, "Overlaps an existing membership")

    first_ever = db.scalar(select(Membership.id).where(Membership.member_id == member.id)) is None
    due = plan.price_paise + (plan.joining_fee_paise if first_ever else 0)

    ms = Membership(gym_id=actor.gym_id, member_id=member.id, membership_plan_id=plan.id,
                    start_date=start, end_date=end, status=S.PENDING, amount_due_paise=due)
    db.add(ms)
    db.flush()
    audit(db, request, actor, "membership.sell", "membership", ms.id,
          {"member_id": member.id, "plan": plan.name, "start": str(start), "end": str(end),
           "due_paise": due})
    db.commit()
    return ms
