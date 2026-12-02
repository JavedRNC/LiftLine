from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import CheckIn, Member, Membership, MembershipStatus, Payment, PaymentStatus, User
from ..schemas import DashboardOut
from .reminders import count_pending
from .common import gym_of, gym_today, month_start, next_day, utc_bounds


def build(db: Session, user: User) -> DashboardOut:
    gym = gym_of(db, user)
    g = user.gym_id
    today = gym_today(gym)

    covering = (Membership.gym_id == g, Membership.status == MembershipStatus.ACTIVE,
                Membership.start_date <= today, Membership.end_date >= today)
    active_members = db.scalar(select(func.count(func.distinct(Membership.member_id)))
                               .where(*covering)) or 0

    todays_checkins = db.scalar(select(func.count()).select_from(CheckIn)
                                .where(CheckIn.gym_id == g, CheckIn.day == today)) or 0

    def revenue(a, b) -> int:
        return db.scalar(select(func.coalesce(func.sum(Payment.amount_paise), 0))
                         .where(Payment.gym_id == g, Payment.status == PaymentStatus.PAID,
                                Payment.paid_at >= a, Payment.paid_at < b)) or 0

    t0, t1 = utc_bounds(gym, today, next_day(today))
    m0, _ = utc_bounds(gym, month_start(today), next_day(today))

    new_members = db.scalar(select(func.count()).select_from(Member)
                            .where(Member.gym_id == g, Member.active.is_(True),
                                   Member.join_date >= month_start(today))) or 0

    expiring = db.scalar(select(func.count()).select_from(Membership)
                         .where(*covering, Membership.end_date <= today + timedelta(days=7))) or 0

    owing = (Membership.gym_id == g,
             Membership.status.in_((MembershipStatus.PENDING, MembershipStatus.ACTIVE,
                                    MembershipStatus.FROZEN)),
             Membership.amount_due_paise > Membership.paid_paise)
    dues = db.scalar(select(func.coalesce(
        func.sum(Membership.amount_due_paise - Membership.paid_paise), 0)).where(*owing)) or 0
    owing_members = db.scalar(select(func.count(func.distinct(Membership.member_id)))
                              .where(*owing)) or 0

    return DashboardOut(active_members=active_members, todays_checkins=todays_checkins,
                        revenue_today_paise=revenue(t0, t1), revenue_month_paise=revenue(m0, t1),
                        new_members_month=new_members, expiring_7_days=expiring,
                        dues_paise=int(dues), members_with_dues=owing_members,
                        pending_reminders=count_pending(db, g, today),
                        upi_to_confirm=db.scalar(select(func.count()).select_from(Payment).where(
                            Payment.gym_id == g, Payment.method == "upi",
                            Payment.status == PaymentStatus.CREATED)) or 0)
