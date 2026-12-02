"""ID cards, visit stats/badges, referrals, personal-training packages."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import current_user, effective_permissions, require
from ..db import get_db
from ..models import (
    Gym, Member, Membership, MembershipPlan, PTPackage, PTSession, PTSubscription, TrainerAssignment, User,
)
from ..schemas_ops import (
    CardOut, PTPackageIn, PTPackageOut, PTSellIn, PTSessionIn, PTSessionOut, PTSubOut, ReferralOut,
    ReferredOut, StatsOut,
)
from ..services import identity, pt as pt_svc, referrals, stats
from ..services.common import gym_of, gym_today
from ..services.members import current_membership
from ..tenancy import get_scoped_or_404, scoped

router = APIRouter(tags=["engage"])


def _me(db: Session, user: User) -> Member:
    me = db.scalar(scoped(Member, user).where(Member.user_id == user.id)) if user.role == "member" else None
    if me is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No member profile for this login")
    return me


def _staff_can_see(db: Session, user: User, member: Member) -> None:
    """Staff with members:view, or a trainer assigned to this member."""
    if user.role == "trainer":
        ok = db.scalar(select(TrainerAssignment.id).where(
            TrainerAssignment.trainer_id == user.id, TrainerAssignment.member_id == member.id,
            TrainerAssignment.active.is_(True)))
        if ok:
            return
    if "members:view" not in effective_permissions(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")


# ---------------------------------------------------------------- ID card
def _card(db: Session, gym: Gym, member: Member, *, printed: bool) -> CardOut:
    today = gym_today(gym)
    cur = current_membership(db, member, today)
    plan = db.get(MembershipPlan, cur.membership_plan_id) if cur else None
    if cur is None:
        latest = db.scalar(select(Membership).where(Membership.member_id == member.id)
                           .order_by(Membership.end_date.desc()))
        status_, valid_till = ("expired" if latest else "none"), (latest.end_date if latest else None)
        if latest:
            plan = db.get(MembershipPlan, latest.membership_plan_id)
    else:
        status_, valid_till = cur.status, cur.end_date
    return CardOut(
        gym_name=gym.name, gym_code=gym.code, gym_phone=gym.phone, logo_url=gym.logo_url,
        branding=gym.branding or {}, member_id=member.id, member_no=identity.display_no(gym, member),
        name=member.name, phone=member.phone, photo_url=member.photo_url,
        plan_name=plan.name if plan else None, status=status_, valid_till=valid_till,
        qr=identity.card_qr(gym, member) if printed else identity.daily_qr(gym, member, today),
        qr_kind="card" if printed else "daily", qr_valid_on=None if printed else today)


@router.get("/me/card", response_model=CardOut)
def my_card(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The member's digital ID card; its QR only works today (screenshots go stale)."""
    return _card(db, gym_of(db, user), _me(db, user), printed=False)


class CardsQuery(BaseModel):
    member_ids: list[int] = Field(default_factory=list, max_length=500)  # empty = all active members


@router.post("/cards", response_model=list[CardOut])
def printable_cards(body: CardsQuery, user: User = Depends(require("members:edit")),
                    db: Session = Depends(get_db)):
    """Data for printed cards. Their QR is the member's long-lived card code (reissue if lost)."""
    gym = gym_of(db, user)
    stmt = scoped(Member, user).where(Member.active.is_(True))
    if body.member_ids:
        stmt = stmt.where(Member.id.in_(body.member_ids))
    members = db.scalars(stmt.order_by(Member.member_no, Member.id).limit(500)).all()
    for m in members:  # members created before ID cards existed
        if not m.member_no:
            identity.assign(db, gym, m)
        elif not m.card_code:
            m.card_code = identity.new_card_code()
    db.commit()
    return [_card(db, gym, m, printed=True) for m in members]


@router.post("/members/{member_id}/card/reissue", response_model=CardOut)
def reissue_card(member_id: int, request: Request, user: User = Depends(require("members:edit")),
                 db: Session = Depends(get_db)):
    """Lost card: new code, the old printed card stops working at check-in immediately."""
    member = get_scoped_or_404(db, Member, member_id, user)
    member.card_code = identity.new_card_code()
    audit(db, request, user, "card.reissue", "member", member.id)
    db.commit()
    return _card(db, gym_of(db, user), member, printed=True)


# ---------------------------------------------------------------- stats & badges
@router.get("/me/stats", response_model=StatsOut)
def my_stats(user: User = Depends(current_user), db: Session = Depends(get_db)):
    gym = gym_of(db, user)
    return stats.for_member(db, gym, _me(db, user), gym_today(gym))


@router.get("/members/{member_id}/stats", response_model=StatsOut)
def member_stats(member_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = get_scoped_or_404(db, Member, member_id, user)
    _staff_can_see(db, user, member)
    gym = gym_of(db, user)
    return stats.for_member(db, gym, member, gym_today(gym))


# ---------------------------------------------------------------- referrals
@router.get("/me/referral", response_model=ReferralOut)
def my_referral(user: User = Depends(current_user), db: Session = Depends(get_db)):
    gym = gym_of(db, user)
    return referrals.summary(db, gym, _me(db, user))


@router.get("/members/{member_id}/referral", response_model=ReferralOut)
def member_referral(member_id: int, user: User = Depends(require("members:view")),
                    db: Session = Depends(get_db)):
    member = get_scoped_or_404(db, Member, member_id, user)
    out = ReferralOut(**referrals.summary(db, gym_of(db, user), member))
    if member.referred_by_id:
        by = db.get(Member, member.referred_by_id)
        out.referred_by = ReferredOut(id=by.id, name=by.name, rewarded=False)
    return out


# ---------------------------------------------------------------- PT packages (catalog)
@router.get("/pt/packages", response_model=list[PTPackageOut])
def list_packages(include_inactive: bool = False, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    stmt = scoped(PTPackage, user)
    if not include_inactive:
        stmt = stmt.where(PTPackage.active.is_(True))
    return db.scalars(stmt.order_by(PTPackage.sessions)).all()


@router.post("/pt/packages", response_model=PTPackageOut, status_code=201)
def create_package(body: PTPackageIn, request: Request, user: User = Depends(require("plans:manage")),
                   db: Session = Depends(get_db)):
    pkg = PTPackage(gym_id=user.gym_id, **body.model_dump())
    db.add(pkg)
    db.flush()
    audit(db, request, user, "pt.package_create", "pt_package", pkg.id, body.model_dump())
    db.commit()
    return pkg


@router.put("/pt/packages/{pkg_id}", response_model=PTPackageOut)
def update_package(pkg_id: int, body: PTPackageIn, request: Request,
                   user: User = Depends(require("plans:manage")), db: Session = Depends(get_db)):
    pkg = get_scoped_or_404(db, PTPackage, pkg_id, user)
    for k, v in body.model_dump().items():
        setattr(pkg, k, v)
    audit(db, request, user, "pt.package_update", "pt_package", pkg.id, body.model_dump())
    db.commit()
    return pkg


# ---------------------------------------------------------------- PT subscriptions
def _sub_out(db: Session, subs: list[PTSubscription]) -> list[PTSubOut]:
    names = dict(db.execute(select(Member.id, Member.name).where(
        Member.id.in_({s.member_id for s in subs}))).all()) if subs else {}
    pkgs = dict(db.execute(select(PTPackage.id, PTPackage.name).where(
        PTPackage.id.in_({s.package_id for s in subs}))).all()) if subs else {}
    trainers = dict(db.execute(select(User.id, User.name).where(
        User.id.in_({s.trainer_id for s in subs if s.trainer_id}))).all()) if subs else {}
    out = []
    for s in subs:
        o = PTSubOut.model_validate(s)
        o.member_name, o.package_name, o.trainer_name = names.get(s.member_id), pkgs.get(s.package_id), trainers.get(s.trainer_id)
        out.append(o)
    return out


@router.post("/pt/subscriptions", response_model=PTSubOut, status_code=201)
def sell_pt(body: PTSellIn, request: Request, user: User = Depends(require("memberships:sell")),
            db: Session = Depends(get_db)):
    if body.discount_paise and "memberships:manage" not in effective_permissions(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed to give discounts")
    sub = pt_svc.sell(db, request, user, body.member_id, body.package_id, body.trainer_id,
                      body.start_date, body.discount_paise)
    return _sub_out(db, [sub])[0]


@router.get("/pt/subscriptions", response_model=list[PTSubOut])
def list_pt(member_id: int | None = None, status_: str | None = Query(default=None, alias="status"),
            user: User = Depends(require("members:view")), db: Session = Depends(get_db)):
    stmt = scoped(PTSubscription, user)
    if member_id is not None:
        stmt = stmt.where(PTSubscription.member_id == member_id)
    if status_:
        stmt = stmt.where(PTSubscription.status == status_)
    if user.role == "trainer":
        stmt = stmt.where(PTSubscription.trainer_id == user.id)
    return _sub_out(db, list(db.scalars(stmt.order_by(PTSubscription.id.desc()).limit(300))))


@router.get("/pt/my-clients", response_model=list[PTSubOut])
def my_clients(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "trainer":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Trainers only")
    subs = db.scalars(scoped(PTSubscription, user).where(PTSubscription.trainer_id == user.id,
                                                         PTSubscription.status == "active")
                      .order_by(PTSubscription.end_date)).all()
    return _sub_out(db, list(subs))


@router.get("/me/pt", response_model=list[PTSubOut])
def my_pt(user: User = Depends(current_user), db: Session = Depends(get_db)):
    me = _me(db, user)
    return _sub_out(db, list(db.scalars(scoped(PTSubscription, user).where(
        PTSubscription.member_id == me.id).order_by(PTSubscription.id.desc()))))


def _visible_sub(db: Session, user: User, sub_id: int) -> PTSubscription:
    sub = get_scoped_or_404(db, PTSubscription, sub_id, user)
    if user.role == "member":
        if _me(db, user).id != sub.member_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "PTSubscription not found")
    elif not pt_svc.can_mark(user, sub) and "members:view" not in effective_permissions(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    return sub


@router.get("/pt/subscriptions/{sub_id}/sessions", response_model=list[PTSessionOut])
def sessions(sub_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    sub = _visible_sub(db, user, sub_id)
    return db.scalars(select(PTSession).where(PTSession.subscription_id == sub.id)
                      .order_by(PTSession.id.desc())).all()


@router.post("/pt/subscriptions/{sub_id}/sessions", response_model=PTSessionOut, status_code=201)
def mark(sub_id: int, request: Request, body: PTSessionIn | None = None,
         user: User = Depends(current_user), db: Session = Depends(get_db)):
    return pt_svc.mark_session(db, request, user, sub_id, (body or PTSessionIn()).notes)


@router.delete("/pt/sessions/{session_id}", response_model=PTSubOut)
def undo(session_id: int, request: Request, user: User = Depends(current_user),
         db: Session = Depends(get_db)):
    return _sub_out(db, [pt_svc.undo_session(db, request, user, session_id)])[0]


class ReasonIn(BaseModel):
    reason: str = Field(min_length=2, max_length=300)


@router.post("/pt/subscriptions/{sub_id}/cancel", response_model=PTSubOut)
def cancel_pt(sub_id: int, body: ReasonIn, request: Request, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    return _sub_out(db, [pt_svc.cancel(db, request, user, sub_id, body.reason)])[0]
