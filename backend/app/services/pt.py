"""Personal-training packages: sell N sessions valid for D days, trainer ticks each one off.

Rules: sessions can only be used between start and end date, while sessions remain, and once the
package is paid (part payment is enough unless the gym requires full payment, same as memberships).
A 30-minute guard stops a double tap from using two sessions. Mistakes can be undone the same day.
"""
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import effective_permissions
from ..models import Gym, Member, PTPackage, PTSession, PTSubscription, User, utcnow
from ..tenancy import get_scoped_or_404
from .common import gym_of, gym_today

DOUBLE_TAP_GUARD = timedelta(minutes=30)


def _aware(dt):
    from datetime import timezone
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def _check_trainer(db: Session, actor: User, trainer_id: int | None) -> None:
    if trainer_id is None:
        return
    t = db.get(User, trainer_id)
    if t is None or t.gym_id != actor.gym_id or t.role != "trainer" or not t.active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "trainer_id is not a trainer in this gym")


def sell(db: Session, request: Request, actor: User, member_id: int, package_id: int,
         trainer_id: int | None, start_date, discount_paise: int) -> PTSubscription:
    member = get_scoped_or_404(db, Member, member_id, actor)
    if not member.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Member is inactive")
    pkg = get_scoped_or_404(db, PTPackage, package_id, actor)
    if not pkg.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Package is not on sale")
    _check_trainer(db, actor, trainer_id)
    if discount_paise > pkg.price_paise:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Discount is more than the price")
    start = start_date or gym_today(gym_of(db, actor))
    sub = PTSubscription(gym_id=actor.gym_id, member_id=member.id, package_id=pkg.id,
                         trainer_id=trainer_id, sessions_total=pkg.sessions, start_date=start,
                         end_date=start + timedelta(days=pkg.validity_days - 1),
                         amount_due_paise=pkg.price_paise - discount_paise,
                         discount_paise=discount_paise)
    db.add(sub)
    db.flush()
    audit(db, request, actor, "pt.sell", "pt", sub.id,
          {"member_id": member.id, "package": pkg.name, "trainer_id": trainer_id,
           "due_paise": sub.amount_due_paise, "discount_paise": discount_paise})
    db.commit()
    return sub


def can_mark(actor: User, sub: PTSubscription) -> bool:
    perms = effective_permissions(actor)
    return sub.trainer_id == actor.id or "memberships:sell" in perms


def _paid_enough(gym: Gym, sub: PTSubscription) -> bool:
    if sub.amount_due_paise == 0:
        return True
    if (gym.settings or {}).get("activate_on_partial", True):
        return sub.paid_paise > 0
    return sub.paid_paise >= sub.amount_due_paise


def mark_session(db: Session, request: Request, actor: User, sub_id: int, notes: str | None) -> PTSession:
    sub = get_scoped_or_404(db, PTSubscription, sub_id, actor, for_update=True)
    if not can_mark(actor, sub):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only this member's trainer or the desk can mark sessions")
    gym = gym_of(db, actor)
    today = gym_today(gym)
    if sub.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Package is {sub.status}")
    if not (sub.start_date <= today <= sub.end_date):
        raise HTTPException(status.HTTP_409_CONFLICT, "Package is not valid today")
    if sub.sessions_left <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "No sessions left")
    if not _paid_enough(gym, sub):
        raise HTTPException(status.HTTP_409_CONFLICT, "Package is not paid yet")
    last = db.scalar(select(PTSession).where(PTSession.subscription_id == sub.id)
                     .order_by(PTSession.id.desc()))
    if last and _aware(last.at) > utcnow() - DOUBLE_TAP_GUARD:
        raise HTTPException(status.HTTP_409_CONFLICT, "A session was already marked in the last 30 minutes")
    s = PTSession(gym_id=actor.gym_id, subscription_id=sub.id, day=today, trainer_id=actor.id,
                  notes=notes)
    db.add(s)
    sub.sessions_used += 1
    if sub.sessions_used >= sub.sessions_total:
        sub.status = "completed"
    db.flush()
    audit(db, request, actor, "pt.session", "pt", sub.id, {"used": sub.sessions_used})
    db.commit()
    return s


def undo_session(db: Session, request: Request, actor: User, session_id: int) -> PTSubscription:
    s = get_scoped_or_404(db, PTSession, session_id, actor, for_update=True)
    sub = db.scalar(select(PTSubscription).where(PTSubscription.id == s.subscription_id).with_for_update())
    today = gym_today(gym_of(db, actor))
    manager = "memberships:manage" in effective_permissions(actor)
    if not manager and not (s.trainer_id == actor.id and s.day == today):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only a manager, or the same trainer on the same day, can undo")
    db.delete(s)
    sub.sessions_used = max(sub.sessions_used - 1, 0)
    if sub.status == "completed":
        sub.status = "active"
    audit(db, request, actor, "pt.session_undo", "pt", sub.id, {"used": sub.sessions_used})
    db.commit()
    return sub


def cancel(db: Session, request: Request, actor: User, sub_id: int, reason: str) -> PTSubscription:
    sub = get_scoped_or_404(db, PTSubscription, sub_id, actor, for_update=True)
    perms = effective_permissions(actor)
    untouched = sub.paid_paise == 0 and sub.sessions_used == 0
    if "memberships:manage" not in perms and not (untouched and "memberships:sell" in perms):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    if sub.status in ("cancelled",):
        raise HTTPException(status.HTTP_409_CONFLICT, "Already cancelled")
    sub.status = "cancelled"
    audit(db, request, actor, "pt.cancel", "pt", sub.id, {"reason": reason, "paid_paise": sub.paid_paise})
    db.commit()
    return sub


def upkeep(db: Session, gym: Gym, today) -> int:
    n = 0
    for sub in db.scalars(select(PTSubscription).where(PTSubscription.gym_id == gym.id,
                                                       PTSubscription.status == "active",
                                                       PTSubscription.end_date < today)):
        sub.status = "expired"
        n += 1
    return n
