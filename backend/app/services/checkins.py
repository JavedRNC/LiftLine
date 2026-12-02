from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import CheckIn, Member, User
from ..schemas import CheckInIn
from ..tenancy import get_scoped_or_404
from . import identity
from .common import gym_of, gym_today
from .members import current_membership
from .memberships import is_frozen_on


def check_in(db: Session, request: Request, actor: User, data: CheckInIn) -> CheckIn:
    gym = gym_of(db, actor)
    today = gym_today(gym)
    if data.qr is not None:
        member = identity.resolve_qr(db, gym, data.qr, today)
        data.method = "qr"
    else:
        member = get_scoped_or_404(db, Member, data.member_id, actor)
    if not member.active:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{member.name} is no longer a member")
    cur = current_membership(db, member, today)
    if cur is None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{member.name}: no active membership for today")
    if cur.status == "frozen" or is_frozen_on(cur, today):
        raise HTTPException(status.HTTP_409_CONFLICT, "Membership is frozen today")
    already = db.scalar(select(CheckIn.id).where(CheckIn.gym_id == actor.gym_id,
                                                 CheckIn.member_id == member.id,
                                                 CheckIn.day == today))
    if already:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{member.name} already checked in today")
    ci = CheckIn(gym_id=actor.gym_id, member_id=member.id, day=today, method=data.method,
                 by=actor.id)
    db.add(ci)
    try:
        db.flush()
    except IntegrityError:  # two desks scanned the same member at the same moment
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Already checked in today")
    audit(db, request, actor, "checkin.create", "checkin", ci.id, {"member_id": member.id})
    db.commit()
    return ci
