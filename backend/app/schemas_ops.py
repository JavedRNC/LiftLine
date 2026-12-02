"""Schemas for Phase 3 (classes, trainers, programs) and Phase 4 (leads, staff, payroll, audit)."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .schemas import ORM, Phone


# ---------------------------------------------------------------- classes
class ClassIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    trainer_id: int | None = None
    starts_at: datetime
    ends_at: datetime
    capacity: int = Field(ge=1, le=500)
    room: str | None = Field(default=None, max_length=60)
    repeat_weeks: int = Field(default=0, ge=0, le=12)  # create N more weekly copies

    @model_validator(mode="after")
    def _times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        if self.starts_at.tzinfo is None:
            raise ValueError("starts_at must include a timezone offset")
        return self


class ClassUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)
    trainer_id: int | None = None
    capacity: int | None = Field(default=None, ge=1, le=500)
    room: str | None = None


class ClassOut(ORM):
    id: int
    title: str
    trainer_id: int | None
    trainer_name: str | None = None
    starts_at: datetime
    ends_at: datetime
    capacity: int
    room: str | None
    cancelled: bool
    booked: int = 0
    waitlist: int = 0
    my_status: str | None = None


class BookIn(BaseModel):
    member_id: int | None = None  # staff booking for a member; members omit it


class BookingOut(ORM):
    id: int
    class_session_id: int
    member_id: int
    member_name: str | None = None
    status: str


class AttendanceIn(BaseModel):
    attended_member_ids: list[int]


# ---------------------------------------------------------------- trainers & programs
class AssignIn(BaseModel):
    member_id: int
    trainer_id: int
    start_date: date | None = None


class AssignOut(ORM):
    id: int
    member_id: int
    trainer_id: int
    start_date: date
    end_date: date | None
    active: bool


class WorkoutItemIn(BaseModel):
    day: str = Field(min_length=1, max_length=16)
    exercise: str = Field(min_length=1, max_length=80)
    sets: int | None = Field(default=None, ge=1, le=50)
    reps: str | None = Field(default=None, max_length=20)
    weight: str | None = Field(default=None, max_length=20)
    rest_seconds: int | None = Field(default=None, ge=0, le=1800)
    notes: str | None = Field(default=None, max_length=200)


class WorkoutItemOut(WorkoutItemIn, ORM):
    id: int
    position: int


class WorkoutPlanIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    notes: str | None = None
    items: list[WorkoutItemIn] = Field(default_factory=list, max_length=200)


class WorkoutPlanOut(ORM):
    id: int
    member_id: int
    title: str
    notes: str | None
    active: bool
    created_by: int | None
    created_at: datetime
    items: list[WorkoutItemOut]


class Meal(BaseModel):
    time: str = Field(max_length=20)
    name: str = Field(max_length=60)
    items: str = Field(max_length=500)


class DietPlanIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    meals: list[Meal] = Field(default_factory=list, max_length=20)
    notes: str | None = None


class DietPlanOut(ORM):
    id: int
    member_id: int
    title: str
    meals: list[Meal]
    notes: str | None
    active: bool
    created_at: datetime


class MeasurementIn(BaseModel):
    measured_on: date | None = None
    weight_kg: float | None = Field(default=None, gt=0, lt=400)
    height_cm: float | None = Field(default=None, gt=30, lt=260)
    body_fat_pct: float | None = Field(default=None, ge=1, le=75)
    chest_cm: float | None = Field(default=None, gt=0, lt=300)
    waist_cm: float | None = Field(default=None, gt=0, lt=300)
    hips_cm: float | None = Field(default=None, gt=0, lt=300)
    arms_cm: float | None = Field(default=None, gt=0, lt=150)
    thighs_cm: float | None = Field(default=None, gt=0, lt=200)


class MeasurementOut(MeasurementIn, ORM):
    id: int
    member_id: int
    measured_on: date
    bmi: float | None


# ---------------------------------------------------------------- leads
LeadStatus = Literal["new", "trial", "converted", "lost"]


class LeadIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Phone
    source: str | None = Field(default=None, max_length=40)
    interest: str | None = Field(default=None, max_length=120)
    follow_up_on: date | None = None
    notes: str | None = None


class LeadUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    status: LeadStatus | None = None
    source: str | None = None
    interest: str | None = None
    follow_up_on: date | None = None
    notes: str | None = None


class LeadOut(ORM):
    id: int
    name: str
    phone: str
    source: str | None
    interest: str | None
    status: str
    follow_up_on: date | None
    notes: str | None
    member_id: int | None
    created_at: datetime


# ---------------------------------------------------------------- staff
class StaffAttendanceOut(ORM):
    id: int
    user_id: int
    day: date
    check_in: datetime | None
    check_out: datetime | None
    status: str


class StaffAttendanceMark(BaseModel):
    user_id: int
    day: date
    status: Literal["present", "absent", "leave", "half"]


class SalaryIn(BaseModel):
    monthly_paise: int = Field(ge=0)
    paid_leaves_per_month: int = Field(default=2, ge=0, le=31)


class PayrollRunIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


class PayrollOut(ORM):
    id: int
    user_id: int
    month: str
    working_days: int
    present_days: float
    leave_days: float
    gross_paise: int
    deductions_paise: int
    bonus_paise: int
    net_paise: int
    status: str
    paid_at: datetime | None


class PayrollAdjust(BaseModel):
    bonus_paise: int | None = Field(default=None, ge=0)
    deductions_paise: int | None = Field(default=None, ge=0)


class AuditOut(ORM):
    id: int
    actor_id: int | None
    actor_name: str | None = None
    action: str
    entity: str
    entity_id: int | None
    summary: dict
    ip: str | None
    at: datetime


class MediaSignOut(BaseModel):
    upload_url: str
    api_key: str
    timestamp: int
    signature: str
    folder: str
    public_id: str


# ---------------------------------------------------------------- ID card, stats, referrals
class CardOut(BaseModel):
    gym_name: str
    gym_code: str
    gym_phone: str | None
    logo_url: str | None
    branding: dict
    member_id: int
    member_no: str
    name: str
    phone: str
    photo_url: str | None
    plan_name: str | None
    status: str  # active / frozen / expired / none
    valid_till: date | None
    qr: str
    qr_kind: Literal["daily", "card"]
    qr_valid_on: date | None = None


class Badge(BaseModel):
    key: str
    title: str
    earned_on: str | None


class StatsOut(BaseModel):
    total_visits: int
    visits_this_month: int
    current_streak: int
    longest_streak: int
    last_visit: str | None
    badges: list[Badge]
    next_badge: dict | None


class ReferredOut(BaseModel):
    id: int
    name: str
    rewarded: bool


class ReferralOut(BaseModel):
    code: str | None
    reward_days: int
    joined: int
    rewarded: int
    days_earned: int
    credit_days: int
    referred: list[ReferredOut]
    share_message: str
    referred_by: ReferredOut | None = None


# ---------------------------------------------------------------- personal training
class PTPackageIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    sessions: int = Field(ge=1, le=200)
    validity_days: int = Field(ge=1, le=730)
    price_paise: int = Field(ge=0)
    active: bool = True


class PTPackageOut(PTPackageIn, ORM):
    id: int


class PTSellIn(BaseModel):
    member_id: int
    package_id: int
    trainer_id: int | None = None
    start_date: date | None = None
    discount_paise: int = Field(default=0, ge=0)


class PTSubOut(ORM):
    id: int
    member_id: int
    member_name: str | None = None
    package_id: int
    package_name: str | None = None
    trainer_id: int | None
    trainer_name: str | None = None
    sessions_total: int
    sessions_used: int
    sessions_left: int
    start_date: date
    end_date: date
    amount_due_paise: int
    discount_paise: int
    paid_paise: int
    balance_paise: int
    status: str


class PTSessionIn(BaseModel):
    notes: str | None = Field(default=None, max_length=300)


class PTSessionOut(ORM):
    id: int
    subscription_id: int
    at: datetime
    day: date
    trainer_id: int | None
    notes: str | None
