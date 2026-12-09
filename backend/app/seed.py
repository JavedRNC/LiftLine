"""Idempotent seed: get-or-create everything, safe on every boot."""
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .services import identity
from .config import Settings
from .models import Gym, Member, MembershipPlan, SaaSPlan, User

log = logging.getLogger("gym.seed")

SAAS_PLANS = [
    {"code": "starter", "name": "Starter", "max_members": 200, "modules": [], "price_paise": 0},
    {"code": "pro", "name": "Pro", "max_members": None,
     "modules": ["classes", "programs", "reminders"], "price_paise": 99900},
]

DEMO_PLANS = [
    ("Day Pass", 1, 10000, 0),
    ("Monthly", 30, 150000, 50000),
    ("Quarterly", 90, 400000, 50000),
    ("Annual", 365, 1200000, 0),
]


def seed_platform(db: Session, s: Settings) -> None:
    for p in SAAS_PLANS:
        if not db.scalar(select(SaaSPlan).where(SaaSPlan.code == p["code"])):
            db.add(SaaSPlan(**p))
    db.flush()

    if s.superadmin_login:
        sa = db.scalar(select(User).where(User.gym_id.is_(None),
                                          User.login_id == s.superadmin_login))
        if sa is None and s.superadmin_password:
            db.add(User(gym_id=None, login_id=s.superadmin_login, name="Platform Admin",
                        role="super_admin", password_hash=hash_password(s.superadmin_password),
                        must_change_password=True))
            log.info("created super admin '%s'", s.superadmin_login)
        elif sa is not None and s.admin_reset_password:
            # Recovery switch: boot once with ADMIN_RESET_PASSWORD set, then remove the env var.
            sa.password_hash = hash_password(s.admin_reset_password)
            sa.must_change_password = True
            sa.failed_logins = 0
            sa.locked_until = None
            sa.active = True
            log.warning("super admin password was reset from ADMIN_RESET_PASSWORD — remove it now")

    if s.seed_demo:
        seed_demo(db, s)
    db.commit()


def seed_demo(db: Session, s: Settings) -> None:
    gym = db.scalar(select(Gym).where(Gym.code == "demo"))
    if gym is None:
        starter = db.scalar(select(SaaSPlan).where(SaaSPlan.code == "pro"))
        gym = Gym(code="demo", name="Demo Fitness Club", phone="+910000000000",
                  timezone="Asia/Kolkata", saas_plan_id=starter.id)
        db.add(gym)
        db.flush()
    for name, days, price, fee in DEMO_PLANS:
        if not db.scalar(select(MembershipPlan).where(MembershipPlan.gym_id == gym.id,
                                                      MembershipPlan.name == name)):
            db.add(MembershipPlan(gym_id=gym.id, name=name, duration_days=days,
                                  price_paise=price, joining_fee_paise=fee))
    if not s.demo_password:
        return  # no demo logins without an explicit DEMO_PASSWORD from env
    pw = hash_password(s.demo_password)
    has_members = db.scalar(select(Member.id).where(Member.gym_id == gym.id).limit(1))
    if s.demo_showcase and not has_members:
        # brand-new demo gym: fill it with a realistic, busy gym for showcasing
        from . import showcase
        from .services.common import gym_today
        db.flush()
        showcase.reset(db, gym)  # drops the bare plans created above; the showcase brings its own
        showcase.build(db, gym, pw, gym_today(gym))
        return
    for login_id, role, name in [("owner", "owner", "Demo Owner"),
                                 ("manager", "manager", "Demo Manager"),
                                 ("desk", "front_desk", "Demo Front Desk"),
                                 ("trainer", "trainer", "Demo Trainer"),
                                 ("9990000001", "member", "Demo Member")]:
        u = db.scalar(select(User).where(User.gym_id == gym.id, User.login_id == login_id))
        if u is None:
            u = User(gym_id=gym.id, login_id=login_id, name=name, role=role, password_hash=pw,
                     must_change_password=False)
            db.add(u)
            db.flush()
        if role == "member" and not db.scalar(select(Member).where(Member.user_id == u.id)):
            m = Member(gym_id=gym.id, name=name, phone=login_id, join_date=date.today(), user_id=u.id)
            db.add(m)
            db.flush()
            identity.assign(db, gym, m)
