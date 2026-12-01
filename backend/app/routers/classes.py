"""Phase 3: class schedule, bookings with waitlist, trainer attendance. Pro module 'classes'."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import current_user, effective_permissions, require, require_module
from ..db import get_db
from ..models import ClassBooking, ClassSession, Gym, Member, Membership, MembershipStatus, User, utcnow
from ..schemas_ops import AttendanceIn, BookIn, BookingOut, ClassIn, ClassOut, ClassUpdate
from ..tenancy import get_scoped_or_404, scoped

router = APIRouter(tags=["classes"], dependencies=[Depends(require_module("classes"))])

BOOKED, WAIT, ATTENDED, CANCELLED, NO_SHOW = "booked", "waitlist", "attended", "cancelled", "no_show"


def _aware(dt: datetime) -> datetime:
    from datetime import timezone
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _counts(db: Session, ids: list[int]) -> dict[int, dict[str, int]]:
    out: dict[int, dict[str, int]] = {i: {} for i in ids}
    if not ids:
        return out
    for cid, st, n in db.execute(select(ClassBooking.class_session_id, ClassBooking.status,
                                        func.count()).where(ClassBooking.class_session_id.in_(ids))
                                 .group_by(ClassBooking.class_session_id, ClassBooking.status)):
        out[cid][st] = n
    return out


def _out(c: ClassSession, counts: dict, trainers: dict, mine: dict) -> ClassOut:
    o = ClassOut.model_validate(c)
    o.booked = counts.get(BOOKED, 0) + counts.get(ATTENDED, 0) + counts.get(NO_SHOW, 0)
    o.waitlist = counts.get(WAIT, 0)
    o.trainer_name = trainers.get(c.trainer_id)
    o.my_status = mine.get(c.id)
    return o


def _check_trainer(db: Session, user: User, trainer_id: int | None) -> None:
    if trainer_id is None:
        return
    t = db.get(User, trainer_id)
    if t is None or t.gym_id != user.gym_id or t.role not in ("trainer", "manager", "owner") or not t.active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "trainer_id is not a trainer in this gym")


def _my_member(db: Session, user: User) -> Member | None:
    if user.role != "member":
        return None
    return db.scalar(scoped(Member, user).where(Member.user_id == user.id))


@router.get("/classes", response_model=list[ClassOut])
def list_classes(start: datetime | None = Query(default=None, alias="from"),
                 end: datetime | None = Query(default=None, alias="to"),
                 include_cancelled: bool = False,
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    start = start or utcnow() - timedelta(hours=2)
    end = end or start + timedelta(days=14)
    if end - start > timedelta(days=62):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Range too long (max 62 days)")
    stmt = scoped(ClassSession, user).where(ClassSession.starts_at >= start,
                                            ClassSession.starts_at < end)
    if not include_cancelled:
        stmt = stmt.where(ClassSession.cancelled.is_(False))
    classes = list(db.scalars(stmt.order_by(ClassSession.starts_at)))
    ids = [c.id for c in classes]
    counts = _counts(db, ids)
    trainers = dict(db.execute(select(User.id, User.name).where(
        User.id.in_({c.trainer_id for c in classes if c.trainer_id}))).all())
    mine = {}
    me = _my_member(db, user)
    if me and ids:
        mine = dict(db.execute(select(ClassBooking.class_session_id, ClassBooking.status).where(
            ClassBooking.member_id == me.id, ClassBooking.class_session_id.in_(ids))).all())
    return [_out(c, counts[c.id], trainers, mine) for c in classes]


@router.post("/classes", response_model=list[ClassOut], status_code=201)
def create_class(body: ClassIn, request: Request, user: User = Depends(require("classes:manage")),
                 db: Session = Depends(get_db)):
    _check_trainer(db, user, body.trainer_id)
    created = []
    for week in range(body.repeat_weeks + 1):
        shift = timedelta(weeks=week)
        c = ClassSession(gym_id=user.gym_id, title=body.title, trainer_id=body.trainer_id,
                         starts_at=body.starts_at + shift, ends_at=body.ends_at + shift,
                         capacity=body.capacity, room=body.room)
        db.add(c)
        created.append(c)
    db.flush()
    audit(db, request, user, "class.create", "class", created[0].id,
          {"title": body.title, "count": len(created)})
    db.commit()
    trainers = {body.trainer_id: db.get(User, body.trainer_id).name} if body.trainer_id else {}
    return [_out(c, {}, trainers, {}) for c in created]


@router.put("/classes/{class_id}", response_model=ClassOut)
def update_class(class_id: int, body: ClassUpdate, request: Request,
                 user: User = Depends(require("classes:manage")), db: Session = Depends(get_db)):
    c = get_scoped_or_404(db, ClassSession, class_id, user, for_update=True)
    changes = body.model_dump(exclude_unset=True)
    if "trainer_id" in changes:
        _check_trainer(db, user, changes["trainer_id"])
    for k, v in changes.items():
        setattr(c, k, v)
    if "capacity" in changes:
        _promote(db, c)
    audit(db, request, user, "class.update", "class", c.id, {k: str(v) for k, v in changes.items()})
    db.commit()
    return _out(c, _counts(db, [c.id])[c.id], {}, {})


@router.delete("/classes/{class_id}", status_code=204)
def cancel_class(class_id: int, request: Request, user: User = Depends(require("classes:manage")),
                 db: Session = Depends(get_db)):
    c = get_scoped_or_404(db, ClassSession, class_id, user, for_update=True)
    c.cancelled = True
    for b in db.scalars(select(ClassBooking).where(ClassBooking.class_session_id == c.id,
                                                   ClassBooking.status.in_((BOOKED, WAIT)))):
        b.status = CANCELLED
    audit(db, request, user, "class.cancel", "class", c.id, {"title": c.title})
    db.commit()


def _promote(db: Session, c: ClassSession) -> None:
    """Fill free seats from the waitlist, first come first served."""
    taken = db.scalar(select(func.count()).select_from(ClassBooking).where(
        ClassBooking.class_session_id == c.id, ClassBooking.status.in_((BOOKED, ATTENDED)))) or 0
    free = c.capacity - taken
    if free <= 0:
        return
    for b in db.scalars(select(ClassBooking).where(ClassBooking.class_session_id == c.id,
                                                   ClassBooking.status == WAIT)
                        .order_by(ClassBooking.id).limit(free)):
        b.status = BOOKED


def _target_member(db: Session, user: User, body: BookIn) -> Member:
    if body.member_id is not None:
        if "classes:book" not in effective_permissions(user):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        return get_scoped_or_404(db, Member, body.member_id, user)
    me = _my_member(db, user)
    if me is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "member_id is required")
    return me


@router.post("/classes/{class_id}/book", response_model=BookingOut)
def book(class_id: int, request: Request, body: BookIn | None = None,
         user: User = Depends(current_user), db: Session = Depends(get_db)):
    body = body or BookIn()
    member = _target_member(db, user, body)
    c = get_scoped_or_404(db, ClassSession, class_id, user, for_update=True)  # serialise seats
    if c.cancelled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Class is cancelled")
    if _aware(c.starts_at) <= utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "Class has already started")
    gym = db.get(Gym, user.gym_id)
    class_day = _aware(c.starts_at).astimezone(ZoneInfo(gym.timezone)).date()
    covered = db.scalar(select(Membership.id).where(
        Membership.member_id == member.id,
        Membership.status.in_((MembershipStatus.ACTIVE, MembershipStatus.FROZEN)),
        Membership.start_date <= class_day, Membership.end_date >= class_day))
    if not covered:
        raise HTTPException(status.HTTP_409_CONFLICT, "No active membership on the class date")

    b = db.scalar(select(ClassBooking).where(ClassBooking.class_session_id == c.id,
                                             ClassBooking.member_id == member.id))
    if b is not None and b.status != CANCELLED:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Already {b.status}")
    taken = db.scalar(select(func.count()).select_from(ClassBooking).where(
        ClassBooking.class_session_id == c.id, ClassBooking.status.in_((BOOKED, ATTENDED)))) or 0
    new_status = BOOKED if taken < c.capacity else WAIT
    if b is None:
        b = ClassBooking(gym_id=user.gym_id, class_session_id=c.id, member_id=member.id,
                         status=new_status)
        db.add(b)
    else:  # rebooking after a cancel goes to the back of the queue
        db.delete(b)
        db.flush()
        b = ClassBooking(gym_id=user.gym_id, class_session_id=c.id, member_id=member.id,
                         status=new_status)
        db.add(b)
    db.flush()
    audit(db, request, user, "class.book", "class", c.id, {"member_id": member.id, "status": new_status})
    db.commit()
    return BookingOut(id=b.id, class_session_id=c.id, member_id=member.id, member_name=member.name,
                      status=b.status)


@router.post("/classes/{class_id}/cancel-booking", response_model=BookingOut)
def cancel_booking(class_id: int, request: Request, body: BookIn | None = None,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    body = body or BookIn()
    member = _target_member(db, user, body)
    c = get_scoped_or_404(db, ClassSession, class_id, user, for_update=True)
    b = db.scalar(select(ClassBooking).where(ClassBooking.class_session_id == c.id,
                                             ClassBooking.member_id == member.id))
    if b is None or b.status not in (BOOKED, WAIT):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active booking")
    b.status = CANCELLED
    db.flush()
    _promote(db, c)
    audit(db, request, user, "class.unbook", "class", c.id, {"member_id": member.id})
    db.commit()
    return BookingOut(id=b.id, class_session_id=c.id, member_id=member.id, member_name=member.name,
                      status=b.status)


def _can_see_roster(user: User, c: ClassSession) -> bool:
    perms = effective_permissions(user)
    if perms & {"classes:manage", "classes:book"}:
        return True
    return "classes:attend" in perms and c.trainer_id == user.id


@router.get("/classes/{class_id}/bookings", response_model=list[BookingOut])
def roster(class_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_scoped_or_404(db, ClassSession, class_id, user)
    if not _can_see_roster(user, c):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    rows = db.execute(select(ClassBooking, Member.name).join(Member, Member.id == ClassBooking.member_id)
                      .where(ClassBooking.class_session_id == c.id).order_by(ClassBooking.id)).all()
    return [BookingOut(id=b.id, class_session_id=c.id, member_id=b.member_id, member_name=n,
                       status=b.status) for b, n in rows]


@router.post("/classes/{class_id}/attendance", response_model=list[BookingOut])
def mark_attendance(class_id: int, body: AttendanceIn, request: Request,
                    user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = get_scoped_or_404(db, ClassSession, class_id, user, for_update=True)
    perms = effective_permissions(user)
    if not ("classes:manage" in perms or ("classes:attend" in perms and c.trainer_id == user.id)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only this class's trainer can mark attendance")
    if _aware(c.starts_at) > utcnow():
        raise HTTPException(status.HTTP_409_CONFLICT, "Class has not started yet")
    attended = set(body.attended_member_ids)
    for b in db.scalars(select(ClassBooking).where(ClassBooking.class_session_id == c.id,
                                                   ClassBooking.status.in_((BOOKED, ATTENDED, NO_SHOW)))):
        b.status = ATTENDED if b.member_id in attended else NO_SHOW
    audit(db, request, user, "class.attendance", "class", c.id, {"attended": len(attended)})
    db.commit()
    return roster(class_id, user, db)
