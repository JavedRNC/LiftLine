from fastapi import HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import generate_temp_password, hash_password
from ..models import Member, Membership, MembershipStatus, User, utcnow
from ..schemas import MemberCreate, MemberUpdate
from ..tenancy import get_scoped_or_404, scoped
from . import identity
from .common import gym_of, gym_today


def login_from_phone(phone: str) -> str:
    return phone.replace(" ", "").replace("-", "")


def _enforce_member_limit(db: Session, user: User) -> None:
    gym = gym_of(db, user)
    limit = gym.saas_plan.max_members if gym.saas_plan else None
    if limit is None:
        return
    count = db.scalar(select(func.count()).select_from(Member)
                      .where(Member.gym_id == user.gym_id, Member.active.is_(True)))
    if count >= limit:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                            f"Member limit ({limit}) reached for this gym's plan")


def create_member(db: Session, request: Request, actor: User,
                  data: MemberCreate) -> tuple[Member, str | None, str | None]:
    _enforce_member_limit(db, actor)
    dup = db.scalar(scoped(Member, actor).where(Member.phone == data.phone,
                                                Member.active.is_(True)))
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, "A member with this phone already exists")

    gym = gym_of(db, actor)
    fields = data.model_dump(exclude={"create_login"})
    fields["join_date"] = fields["join_date"] or gym_today(gym)
    referral = fields.pop("referral_code", None)
    member = Member(gym_id=actor.gym_id, **fields)
    db.add(member)
    db.flush()
    identity.assign(db, gym, member)
    if referral:
        from .referrals import link_referrer
        link_referrer(db, gym, member, referral)

    login_id = temp = None
    if data.create_login:
        login_id = login_from_phone(data.phone)
        taken = db.scalar(select(User.id).where(User.gym_id == actor.gym_id,
                                                User.login_id == login_id))
        if taken:
            raise HTTPException(status.HTTP_409_CONFLICT, "Login ID (phone) already in use")
        temp = generate_temp_password()
        u = User(gym_id=actor.gym_id, login_id=login_id, name=member.name, role="member",
                 password_hash=hash_password(temp, temp=True), must_change_password=True)
        db.add(u)
        db.flush()
        member.user_id = u.id

    audit(db, request, actor, "member.create", "member", member.id,
          {"name": member.name, "login": bool(login_id)})
    db.commit()
    return member, login_id, temp


def list_members(db: Session, actor: User, q: str | None, include_inactive: bool,
                 page: int, page_size: int) -> tuple[list[Member], int]:
    stmt = scoped(Member, actor)
    if not include_inactive:
        stmt = stmt.where(Member.active.is_(True))
    if q:
        like = f"%{q.strip()}%"  # bound parameter — never string-built SQL
        stmt = stmt.where(or_(Member.name.ilike(like), Member.phone.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Member.name, Member.id)
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return list(rows), total


def current_membership(db: Session, member: Member, today) -> Membership | None:
    return db.scalar(
        select(Membership)
        .where(Membership.member_id == member.id,
               Membership.status.in_((MembershipStatus.ACTIVE, MembershipStatus.FROZEN)),
               Membership.start_date <= today, Membership.end_date >= today)
        .order_by(Membership.end_date.desc())
    )


def update_member(db: Session, request: Request, actor: User, member_id: int,
                  data: MemberUpdate) -> Member:
    member = get_scoped_or_404(db, Member, member_id, actor)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("photo_url"):
        from ..routers.ops import is_trusted_media_url
        if not is_trusted_media_url(changes["photo_url"], actor.gym_id):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "photo_url must be an uploaded LiftLine image")
    if "phone" in changes and changes["phone"] and changes["phone"] != member.phone:
        new_phone = changes["phone"]
        dup = db.scalar(scoped(Member, actor).where(Member.phone == new_phone, Member.active.is_(True),
                                                    Member.id != member.id))
        if dup:
            raise HTTPException(status.HTTP_409_CONFLICT, "Another member has this phone")
        if member.user_id:  # app login is the phone number: move it too
            u = db.get(User, member.user_id)
            new_login = login_from_phone(new_phone)
            if u and u.login_id == login_from_phone(member.phone):
                taken = db.scalar(select(User.id).where(User.gym_id == actor.gym_id,
                                                        User.login_id == new_login, User.id != u.id))
                if taken:
                    raise HTTPException(status.HTTP_409_CONFLICT, "That phone is already used as a login")
                u.login_id = new_login
    before = {k: getattr(member, k) for k in changes}
    for k, v in changes.items():
        setattr(member, k, v)
    audit(db, request, actor, "member.update", "member", member.id,
          {"before": {k: str(v) for k, v in before.items()},
           "after": {k: str(v) for k, v in changes.items()}})
    db.commit()
    return member


def soft_delete_member(db: Session, request: Request, actor: User, member_id: int) -> None:
    member = get_scoped_or_404(db, Member, member_id, actor)
    if not member.active:
        return
    member.active = False
    member.deleted_at = utcnow()
    if member.user_id:
        u = db.get(User, member.user_id)
        if u:
            u.active = False
            # free the phone-based login so the person can rejoin later with the same number
            u.login_id = f"{u.login_id}~removed{u.id}"[:64]
    audit(db, request, actor, "member.delete", "member", member.id, {"name": member.name})
    db.commit()
