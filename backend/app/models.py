"""SQLAlchemy models. Every tenant-owned row carries gym_id. Money is stored in paise (int)."""
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Timestamps are always stored as UTC and always come back timezone-aware (UTC).

    Postgres (timestamptz) already behaves like this; SQLite stores no offset at all, so without
    this an aware 18:30+05:30 was saved as 18:30 and read back as "18:30" with no zone — off by
    the gym's offset in every app. Naive values handed to us are treated as UTC.
    """
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        value = value.astimezone(timezone.utc)
        return value.replace(tzinfo=None) if dialect.name == "sqlite" else value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utcnow, onupdate=utcnow
    )


class TenantMixin:
    gym_id: Mapped[int] = mapped_column(ForeignKey("gyms.id"), index=True)


# ---------------------------------------------------------------- platform / tenancy
class SaaSPlan(TimestampMixin, Base):
    __tablename__ = "saas_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    max_members: Mapped[int | None] = mapped_column(Integer, nullable=True)  # None = unlimited
    modules: Mapped[list] = mapped_column(JSON, default=list)  # feature flags e.g. ["classes"]
    price_paise: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Gym(TimestampMixin, Base):
    __tablename__ = "gyms"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)  # used at login: gym_code
    name: Mapped[str] = mapped_column(String(120))
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    saas_plan_id: Mapped[int | None] = mapped_column(ForeignKey("saas_plans.id"), nullable=True)
    suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    branding: Mapped[dict] = mapped_column(JSON, default=dict)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)  # check-in method, hours…
    invoice_seq: Mapped[int] = mapped_column(Integer, default=0)
    member_seq: Mapped[int] = mapped_column(Integer, default=0)
    # GST: prices are GST-inclusive; rate in basis points (1800 = 18%). None = not registered.
    gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
    gst_rate_bp: Mapped[int] = mapped_column(Integer, default=1800)
    # Direct UPI (no gateway): members pay to this VPA, staff confirm receipt.
    upi_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # Each gym collects into its OWN Razorpay account. Secrets are Fernet-encrypted at rest.
    razorpay_key_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    razorpay_key_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    razorpay_webhook_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)

    saas_plan: Mapped[SaaSPlan | None] = relationship()

    @property
    def saas_plan_code(self) -> str | None:
        return self.saas_plan.code if self.saas_plan else None


class User(TimestampMixin, Base):
    """A login identity. gym_id is NULL only for super_admin."""

    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("gym_id", "login_id", name="uq_user_gym_login"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    gym_id: Mapped[int | None] = mapped_column(ForeignKey("gyms.id"), index=True, nullable=True)
    login_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    permissions: Mapped[list] = mapped_column(JSON, default=list)  # extra grants for staff
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


# ---------------------------------------------------------------- members & memberships
class Member(TimestampMixin, TenantMixin, Base):
    __tablename__ = "members"
    __table_args__ = (Index("ix_member_gym_phone", "gym_id", "phone"),
                      UniqueConstraint("gym_id", "member_no", name="uq_member_no"),
                      UniqueConstraint("gym_id", "referral_code", name="uq_member_referral"))
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(200), nullable=True)
    dob: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(16), nullable=True)
    photo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    emergency_contact: Mapped[str | None] = mapped_column(String(120), nullable=True)
    join_date: Mapped[date] = mapped_column(Date)
    health_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    # ID card: per-gym member number + secret code printed on the physical card (reissuable)
    member_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    card_code: Mapped[str | None] = mapped_column(String(24), unique=True, nullable=True)
    # Referrals
    referral_code: Mapped[str | None] = mapped_column(String(12), nullable=True)
    referred_by_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    bonus_days: Mapped[int] = mapped_column(Integer, default=0)  # earned, not yet applied


class MembershipPlan(TimestampMixin, TenantMixin, Base):
    __tablename__ = "membership_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    duration_days: Mapped[int] = mapped_column(Integer)
    price_paise: Mapped[int] = mapped_column(Integer)
    joining_fee_paise: Mapped[int] = mapped_column(Integer, default=0)
    max_freeze_days: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class MembershipStatus:
    PENDING = "pending_payment"
    ACTIVE = "active"
    EXPIRED = "expired"
    FROZEN = "frozen"
    CANCELLED = "cancelled"


class Membership(TimestampMixin, TenantMixin, Base):
    """A purchased plan. Renewal creates a new row — history is never overwritten."""

    __tablename__ = "memberships"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    membership_plan_id: Mapped[int] = mapped_column(ForeignKey("membership_plans.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)  # inclusive last valid day
    status: Mapped[str] = mapped_column(String(20), default=MembershipStatus.PENDING)
    amount_due_paise: Mapped[int] = mapped_column(Integer)  # after discount
    discount_paise: Mapped[int] = mapped_column(Integer, default=0)
    paid_paise: Mapped[int] = mapped_column(Integer, default=0)
    freeze_days_used: Mapped[int] = mapped_column(Integer, default=0)
    frozen_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    frozen_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    plan: Mapped[MembershipPlan] = relationship()

    @property
    def balance_paise(self) -> int:
        return max(self.amount_due_paise - self.paid_paise, 0)


class PaymentStatus:
    CREATED = "created"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class Payment(TimestampMixin, TenantMixin, Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    membership_id: Mapped[int | None] = mapped_column(ForeignKey("memberships.id"), nullable=True)
    pt_subscription_id: Mapped[int | None] = mapped_column(ForeignKey("pt_subscriptions.id"),
                                                           nullable=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(16))  # cash/upi/card/razorpay
    status: Mapped[str] = mapped_column(String(16), default=PaymentStatus.CREATED)
    razorpay_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    invoice_no: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=True)
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    refunded_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    taken_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)


# ---------------------------------------------------------------- attendance
class CheckIn(TimestampMixin, TenantMixin, Base):
    __tablename__ = "checkins"
    __table_args__ = (Index("ix_checkin_gym_day", "gym_id", "day"),
                      UniqueConstraint("member_id", "day", name="uq_checkin_member_day"))
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    day: Mapped[date] = mapped_column(Date)  # local date in the gym's timezone
    method: Mapped[str] = mapped_column(String(16), default="manual")  # qr/manual/biometric
    by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


# ---------------------------------------------------------------- ops
class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    gym_id: Mapped[int | None] = mapped_column(ForeignKey("gyms.id"), index=True, nullable=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(64))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class Notification(TimestampMixin, TenantMixin, Base):
    """Log of every reminder/message sent (or queued) to a member."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notif_member_kind_day", "member_id", "kind", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(32))  # expiry_soon/expired/dues/birthday/custom
    channel: Mapped[str] = mapped_column(String(16))  # whatsapp/whatsapp_link/sms/push
    day: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued/sent/failed
    message: Mapped[str] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(String(300), nullable=True)


# ---------------------------------------------------------------- classes & programs (Phase 3)
class ClassSession(TimestampMixin, TenantMixin, Base):
    __tablename__ = "class_sessions"
    __table_args__ = (Index("ix_class_gym_start", "gym_id", "starts_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    trainer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(80))
    starts_at: Mapped[datetime] = mapped_column(UTCDateTime())
    ends_at: Mapped[datetime] = mapped_column(UTCDateTime())
    capacity: Mapped[int] = mapped_column(Integer)
    room: Mapped[str | None] = mapped_column(String(60), nullable=True)
    cancelled: Mapped[bool] = mapped_column(Boolean, default=False)


class ClassBooking(TimestampMixin, TenantMixin, Base):
    __tablename__ = "class_bookings"
    __table_args__ = (UniqueConstraint("class_session_id", "member_id", name="uq_booking"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    class_session_id: Mapped[int] = mapped_column(ForeignKey("class_sessions.id"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    status: Mapped[str] = mapped_column(String(16))  # booked/waitlist/attended/cancelled/no_show


class TrainerAssignment(TimestampMixin, TenantMixin, Base):
    __tablename__ = "trainer_assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    trainer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class WorkoutPlan(TimestampMixin, TenantMixin, Base):
    __tablename__ = "workout_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    items: Mapped[list["WorkoutPlanItem"]] = relationship(
        cascade="all, delete-orphan", order_by="WorkoutPlanItem.position")


class WorkoutPlanItem(Base):
    __tablename__ = "workout_plan_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    workout_plan_id: Mapped[int] = mapped_column(ForeignKey("workout_plans.id"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    day: Mapped[str] = mapped_column(String(16))  # mon..sun or day1..day7
    exercise: Mapped[str] = mapped_column(String(80))
    sets: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reps: Mapped[str | None] = mapped_column(String(20), nullable=True)
    weight: Mapped[str | None] = mapped_column(String(20), nullable=True)
    rest_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(String(200), nullable=True)


class DietPlan(TimestampMixin, TenantMixin, Base):
    __tablename__ = "diet_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(80))
    meals: Mapped[list] = mapped_column(JSON, default=list)  # [{time, name, items}]
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class BodyMeasurement(TimestampMixin, TenantMixin, Base):
    __tablename__ = "body_measurements"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    measured_on: Mapped[date] = mapped_column(Date)
    weight_kg: Mapped[float | None] = mapped_column(nullable=True)
    height_cm: Mapped[float | None] = mapped_column(nullable=True)
    body_fat_pct: Mapped[float | None] = mapped_column(nullable=True)
    chest_cm: Mapped[float | None] = mapped_column(nullable=True)
    waist_cm: Mapped[float | None] = mapped_column(nullable=True)
    hips_cm: Mapped[float | None] = mapped_column(nullable=True)
    arms_cm: Mapped[float | None] = mapped_column(nullable=True)
    thighs_cm: Mapped[float | None] = mapped_column(nullable=True)
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    @property
    def bmi(self) -> float | None:
        if self.weight_kg and self.height_cm:
            return round(self.weight_kg / (self.height_cm / 100) ** 2, 1)
        return None


# ---------------------------------------------------------------- ops (Phase 4)
class Lead(TimestampMixin, TenantMixin, Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), index=True)
    source: Mapped[str | None] = mapped_column(String(40), nullable=True)  # walk-in/web/referral…
    interest: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="new")  # new/trial/converted/lost
    follow_up_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    member_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class StaffAttendance(TimestampMixin, TenantMixin, Base):
    __tablename__ = "staff_attendance"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_staff_day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    day: Mapped[date] = mapped_column(Date)
    check_in: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    check_out: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="present")  # present/absent/leave/half


class StaffSalary(TimestampMixin, TenantMixin, Base):
    """Monthly salary setting per staff member."""

    __tablename__ = "staff_salaries"
    __table_args__ = (UniqueConstraint("user_id", name="uq_salary_user"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    monthly_paise: Mapped[int] = mapped_column(Integer)
    paid_leaves_per_month: Mapped[int] = mapped_column(Integer, default=2)


class Payroll(TimestampMixin, TenantMixin, Base):
    __tablename__ = "payroll"
    __table_args__ = (UniqueConstraint("user_id", "month", name="uq_payroll_month"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    month: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    working_days: Mapped[int] = mapped_column(Integer)
    present_days: Mapped[float] = mapped_column()
    leave_days: Mapped[float] = mapped_column(default=0)
    gross_paise: Mapped[int] = mapped_column(Integer)
    deductions_paise: Mapped[int] = mapped_column(Integer, default=0)
    bonus_paise: Mapped[int] = mapped_column(Integer, default=0)
    net_paise: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft/paid
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)


# ---------------------------------------------------------------- referrals
class ReferralReward(TimestampMixin, TenantMixin, Base):
    """One reward per referred member, granted when their first paid membership activates."""

    __tablename__ = "referral_rewards"
    __table_args__ = (UniqueConstraint("referred_id", name="uq_referral_referred"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    referrer_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    referred_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    days: Mapped[int] = mapped_column(Integer)
    applied_to_membership_id: Mapped[int | None] = mapped_column(ForeignKey("memberships.id"),
                                                                 nullable=True)
    status: Mapped[str] = mapped_column(String(12))  # applied / credited (waiting for next plan)


# ---------------------------------------------------------------- personal training
class PTPackage(TimestampMixin, TenantMixin, Base):
    __tablename__ = "pt_packages"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    sessions: Mapped[int] = mapped_column(Integer)
    validity_days: Mapped[int] = mapped_column(Integer)
    price_paise: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class PTSubscription(TimestampMixin, TenantMixin, Base):
    __tablename__ = "pt_subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("pt_packages.id"))
    trainer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    sessions_total: Mapped[int] = mapped_column(Integer)
    sessions_used: Mapped[int] = mapped_column(Integer, default=0)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    amount_due_paise: Mapped[int] = mapped_column(Integer)
    discount_paise: Mapped[int] = mapped_column(Integer, default=0)
    paid_paise: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active/completed/expired/cancelled

    @property
    def balance_paise(self) -> int:
        return max(self.amount_due_paise - self.paid_paise, 0)

    @property
    def sessions_left(self) -> int:
        return max(self.sessions_total - self.sessions_used, 0)


class PTSession(TimestampMixin, TenantMixin, Base):
    __tablename__ = "pt_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    subscription_id: Mapped[int] = mapped_column(ForeignKey("pt_subscriptions.id"), index=True)
    at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    day: Mapped[date] = mapped_column(Date)
    trainer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
