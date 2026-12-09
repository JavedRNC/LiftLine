"""Pydantic v2 request/response models."""
from datetime import date, datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

T = TypeVar("T")

# bcrypt only uses the first 72 bytes; cap length so nothing is silently ignored.
Password = Field(min_length=8, max_length=72)
Phone = Field(min_length=6, max_length=20, pattern=r"^\+?[0-9 \-]{6,20}$")
Code = Field(min_length=2, max_length=32, pattern=r"^[a-z0-9][a-z0-9\-]*$")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------- auth
class LoginIn(BaseModel):
    gym_code: str | None = Field(default=None, max_length=32)  # omitted only by super_admin
    login_id: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    must_change_password: bool
    role: str


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Password


class MeOut(ORM):
    id: int
    gym_id: int | None
    login_id: str
    name: str
    role: str
    must_change_password: bool
    permissions: list[str] = []
    member_id: int | None = None


# ---------------------------------------------------------------- platform
class GymCreate(BaseModel):
    code: str = Code
    name: str = Field(min_length=1, max_length=120)
    phone: str | None = None
    address: str | None = None
    timezone: str = "Asia/Kolkata"
    saas_plan_code: str = "starter"
    owner_login_id: str = Field(min_length=3, max_length=64)
    owner_name: str = Field(min_length=1, max_length=120)


class GymOut(ORM):
    id: int
    code: str
    name: str
    phone: str | None
    timezone: str
    currency: str
    suspended: bool
    saas_plan_id: int | None
    saas_plan_code: str | None = None


class GymCreated(BaseModel):
    gym: GymOut
    owner_login_id: str
    owner_temp_password: str  # shown once, must be changed at first login


class GymUpdate(BaseModel):
    name: str | None = None
    suspended: bool | None = None
    saas_plan_code: str | None = None


# ---------------------------------------------------------------- staff
class StaffCreate(BaseModel):
    login_id: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    role: Literal["manager", "trainer", "front_desk"]
    permissions: list[str] = []


class StaffOut(ORM):
    id: int
    login_id: str
    name: str
    role: str
    permissions: list[str]
    active: bool


class PasswordResetOut(BaseModel):
    login_id: str
    name: str
    temp_password: str


class StaffCreated(BaseModel):
    staff: StaffOut
    temp_password: str


# ---------------------------------------------------------------- plans
class PlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    duration_days: int = Field(ge=1, le=3660)
    price_paise: int = Field(ge=0)
    joining_fee_paise: int = Field(default=0, ge=0)
    max_freeze_days: int = Field(default=0, ge=0, le=365)
    description: str | None = None
    active: bool = True


class PlanOut(ORM):
    id: int
    name: str
    duration_days: int
    price_paise: int
    joining_fee_paise: int
    max_freeze_days: int
    description: str | None
    active: bool


# ---------------------------------------------------------------- members
class MemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Phone
    email: EmailStr | None = None
    dob: date | None = None
    gender: Literal["male", "female", "other"] | None = None
    emergency_contact: str | None = Field(default=None, max_length=120)
    join_date: date | None = None
    health_notes: str | None = None


class MemberCreate(MemberIn):
    create_login: bool = True
    referral_code: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{4,12}$")


class MemberUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, min_length=6, max_length=20,
                              pattern=r"^\+?[0-9 \-]{6,20}$")
    email: EmailStr | None = None
    dob: date | None = None
    gender: Literal["male", "female", "other"] | None = None
    emergency_contact: str | None = None
    health_notes: str | None = None
    photo_url: str | None = Field(default=None, max_length=500)  # must be our Cloudinary folder


class MemberOut(ORM):
    id: int
    member_no: int | None = None
    name: str
    phone: str
    email: str | None
    dob: date | None
    gender: str | None
    photo_url: str | None
    emergency_contact: str | None
    join_date: date
    active: bool
    user_id: int | None


class MemberDetail(MemberOut):
    health_notes: str | None
    current_membership: "MembershipOut | None" = None


class MemberCreated(BaseModel):
    member: MemberOut
    login_id: str | None = None
    temp_password: str | None = None  # shown once


# ---------------------------------------------------------------- memberships & payments
class MembershipSell(BaseModel):
    member_id: int
    plan_id: int
    start_date: date | None = None  # defaults to today, or the day after the current one ends
    discount_paise: int = Field(default=0, ge=0)  # needs memberships:manage when > 0
    note: str | None = Field(default=None, max_length=300)


class MembershipOut(ORM):
    id: int
    member_id: int
    membership_plan_id: int
    start_date: date
    end_date: date
    status: str
    amount_due_paise: int
    discount_paise: int
    paid_paise: int
    balance_paise: int
    freeze_days_used: int
    frozen_from: date | None
    frozen_until: date | None
    note: str | None


class PaymentIn(BaseModel):
    membership_id: int | None = None
    pt_subscription_id: int | None = None  # exactly one of the two
    method: Literal["cash", "upi", "card"]
    amount_paise: int = Field(gt=0)  # may be less than the balance (part payment)
    note: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _one_target(self):
        if (self.membership_id is None) == (self.pt_subscription_id is None):
            raise ValueError("Send either membership_id or pt_subscription_id")
        return self


class PaymentOut(ORM):
    id: int
    member_id: int
    membership_id: int | None
    amount_paise: int
    method: str
    status: str
    pt_subscription_id: int | None = None
    invoice_no: str | None
    paid_at: datetime | None
    refunded_at: datetime | None
    taken_by: int | None
    note: str | None


# ---------------------------------------------------------------- check-ins
class CheckInIn(BaseModel):
    member_id: int | None = None  # manual / search
    qr: str | None = Field(default=None, max_length=200)  # scanned app QR or printed card
    method: Literal["qr", "manual", "biometric"] = "manual"

    @model_validator(mode="after")
    def _one(self):
        if (self.member_id is None) == (self.qr is None):
            raise ValueError("Send either member_id or qr")
        return self


class CheckInOut(ORM):
    id: int
    member_id: int
    at: datetime
    day: date
    method: str
    by: int | None


# ---------------------------------------------------------------- dashboard
class DashboardOut(BaseModel):
    active_members: int
    todays_checkins: int
    revenue_today_paise: int
    revenue_month_paise: int
    new_members_month: int
    expiring_7_days: int
    dues_paise: int = 0
    members_with_dues: int = 0
    pending_reminders: int = 0
    upi_to_confirm: int = 0


# ---------------------------------------------------------------- phase 2
class FreezeIn(BaseModel):
    days: int = Field(ge=1, le=365)
    from_date: date | None = None  # default: today


class CancelIn(BaseModel):
    reason: str = Field(min_length=2, max_length=300)


class RefundIn(BaseModel):
    reason: str = Field(min_length=2, max_length=200)


class DueOut(BaseModel):
    membership: MembershipOut
    member_name: str
    member_phone: str
    plan_name: str


class RazorpayOrderOut(BaseModel):
    order_id: str
    amount_paise: int
    currency: str
    key_id: str
    payment_id: int
    name: str
    description: str
    prefill_name: str
    prefill_contact: str


class RazorpayVerifyIn(BaseModel):
    razorpay_order_id: str = Field(max_length=64)
    razorpay_payment_id: str = Field(max_length=64)
    razorpay_signature: str = Field(max_length=256)


class PayLinkOut(BaseModel):
    url: str
    expires_at: datetime


class ImportResult(BaseModel):
    ok: bool
    rows: int
    created: int = 0
    errors: list[dict] = []


class GymSettingsOut(BaseModel):
    code: str
    name: str
    phone: str | None
    address: str | None
    logo_url: str | None
    timezone: str
    currency: str
    gstin: str | None
    gst_rate_bp: int
    branding: dict
    settings: dict
    razorpay_key_id: str | None
    razorpay_configured: bool
    razorpay_webhook_configured: bool
    online_payments: bool  # apps show "pay online" only when this is true
    upi_id: str | None = None
    upi_payments: bool = False  # direct UPI available (no gateway; staff confirm)
    saas_plan: str | None
    modules: list[str]


TemplateKind = Literal["expiry_soon", "expired", "dues", "birthday"]


class GymRules(BaseModel):
    """The only keys allowed in Gym.settings, with types and limits."""
    model_config = ConfigDict(extra="forbid")
    activate_on_partial: bool | None = None
    reminders_enabled: bool | None = None
    reminder_days_before: list[Annotated[int, Field(ge=0, le=60)]] | None = Field(default=None, max_length=10)
    reminder_days_after: list[Annotated[int, Field(ge=1, le=60)]] | None = Field(default=None, max_length=10)
    birthday_wishes: bool | None = None
    templates: dict[TemplateKind, Annotated[str, Field(max_length=500)]] | None = None
    weekly_off: list[Annotated[int, Field(ge=0, le=6)]] | None = Field(default=None, max_length=7)
    working_hours: str | None = Field(default=None, max_length=200)
    checkin_method: Literal["qr", "manual", "both"] | None = None
    referral_reward_days: int | None = Field(default=None, ge=0, le=90)


class Branding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    primary_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    # default look for everyone in the gym; each person can still pick their own on their device
    theme: Literal["blaze", "midnight", "iron", "royal", "ocean", "forest", "rose"] | None = None


class GymSettingsIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = None
    address: str | None = None
    logo_url: str | None = Field(default=None, max_length=500, pattern=r"^https://[^\s<>\"']+$")
    timezone: str | None = None
    gstin: str | None = Field(default=None, pattern=r"^[0-9A-Z]{15}$")
    gst_rate_bp: int | None = Field(default=None, ge=0, le=2800)
    upi_id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z0-9]{2,64}$")
    branding: Branding | None = None
    settings: GymRules | None = None
    razorpay_key_id: str | None = Field(default=None, max_length=64)
    razorpay_key_secret: str | None = Field(default=None, max_length=128)  # write-only
    razorpay_webhook_secret: str | None = Field(default=None, max_length=128)  # write-only


class ReminderOut(BaseModel):
    id: int
    member_id: int | None
    member_name: str | None
    phone: str | None
    kind: str
    channel: str
    status: str
    day: date
    message: str
    whatsapp_url: str | None = None


class UpiRequestOut(BaseModel):
    uri: str  # upi://pay?... — open it, or show it as a QR code
    upi_id: str
    payee_name: str
    amount_paise: int
    membership_id: int


class UpiClaimIn(BaseModel):
    amount_paise: int | None = Field(default=None, gt=0)  # default: the whole balance
    reference: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{6,30}$")  # UPI ref / UTR


class UpiPendingOut(BaseModel):
    payment: PaymentOut
    member_name: str
    member_phone: str
    plan_name: str | None
    created_at: datetime


class JobResult(BaseModel):
    gyms: int
    expired: int
    reminders_queued: int
    reminders_sent: int
    reminders_failed: int


MemberDetail.model_rebuild()
