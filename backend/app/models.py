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

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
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

    saas_plan: Mapped[SaaSPlan | None] = relationship()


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
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------- members & memberships
class Member(TimestampMixin, TenantMixin, Base):
    __tablename__ = "members"
    __table_args__ = (Index("ix_member_gym_phone", "gym_id", "phone"),)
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
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MembershipPlan(TimestampMixin, TenantMixin, Base):
    __tablename__ = "membership_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    duration_days: Mapped[int] = mapped_column(Integer)
    price_paise: Mapped[int] = mapped_column(Integer)
    joining_fee_paise: Mapped[int] = mapped_column(Integer, default=0)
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
    amount_due_paise: Mapped[int] = mapped_column(Integer)
    freeze_days_used: Mapped[int] = mapped_column(Integer, default=0)

    plan: Mapped[MembershipPlan] = relationship()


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
    amount_paise: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(16))  # cash/upi/card/razorpay
    status: Mapped[str] = mapped_column(String(16), default=PaymentStatus.CREATED)
    razorpay_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    invoice_no: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    taken_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


# ---------------------------------------------------------------- attendance
class CheckIn(TimestampMixin, TenantMixin, Base):
    __tablename__ = "checkins"
    __table_args__ = (Index("ix_checkin_gym_day", "gym_id", "day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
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
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
