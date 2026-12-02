"""Phase 4/5: leads, staff attendance & payroll, audit log, Excel reports, media upload signing."""
import calendar
import hashlib
import io
import time
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import STAFF_ROLES, current_user, require
from ..config import get_settings
from ..db import get_db
from ..models import (
    AuditLog, CheckIn, Lead, Member, Membership, MembershipPlan, Payment, PaymentStatus, Payroll,
    StaffAttendance, StaffSalary, User, utcnow,
)
from ..xlsx import append_row
from ..schemas import MemberCreate, MemberCreated, MemberOut
from ..schemas_ops import (
    AuditOut, LeadIn, LeadOut, LeadUpdate, MediaSignOut, PayrollAdjust, PayrollOut, PayrollRunIn,
    SalaryIn, StaffAttendanceMark, StaffAttendanceOut,
)
from ..services import members as member_svc
from ..services.common import gym_of, gym_today, utc_bounds
from ..tenancy import get_scoped_or_404, scoped

router = APIRouter(tags=["ops"])


# ---------------------------------------------------------------- leads
@router.get("/leads", response_model=list[LeadOut])
def list_leads(status_: str | None = Query(default=None, alias="status"),
               q: str | None = Query(default=None, max_length=80),
               user: User = Depends(require("leads:manage")), db: Session = Depends(get_db)):
    stmt = scoped(Lead, user)
    if status_:
        stmt = stmt.where(Lead.status == status_)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Lead.name.ilike(like), Lead.phone.ilike(like)))
    return db.scalars(stmt.order_by(Lead.id.desc()).limit(500)).all()


@router.get("/leads/follow-ups", response_model=list[LeadOut])
def follow_ups(user: User = Depends(require("leads:manage")), db: Session = Depends(get_db)):
    today = gym_today(gym_of(db, user))
    return db.scalars(scoped(Lead, user).where(Lead.status.in_(("new", "trial")),
                                               Lead.follow_up_on.is_not(None),
                                               Lead.follow_up_on <= today)
                      .order_by(Lead.follow_up_on)).all()


@router.post("/leads", response_model=LeadOut, status_code=201)
def create_lead(body: LeadIn, request: Request, user: User = Depends(require("leads:manage")),
                db: Session = Depends(get_db)):
    lead = Lead(gym_id=user.gym_id, owner_id=user.id, **body.model_dump())
    db.add(lead)
    db.flush()
    audit(db, request, user, "lead.create", "lead", lead.id, {"name": lead.name})
    db.commit()
    return lead


@router.put("/leads/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, body: LeadUpdate, user: User = Depends(require("leads:manage")),
                db: Session = Depends(get_db)):
    lead = get_scoped_or_404(db, Lead, lead_id, user)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("status") == "converted" and lead.member_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Use /convert to turn a lead into a member")
    for k, v in changes.items():
        setattr(lead, k, v)
    db.commit()
    return lead


@router.post("/leads/{lead_id}/convert", response_model=MemberCreated, status_code=201)
def convert_lead(lead_id: int, request: Request, create_login: bool = True,
                 user: User = Depends(require("leads:manage", "members:edit")),
                 db: Session = Depends(get_db)):
    lead = get_scoped_or_404(db, Lead, lead_id, user)
    if lead.member_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Lead already converted")
    member, login_id, temp = member_svc.create_member(
        db, request, user, MemberCreate(name=lead.name, phone=lead.phone, create_login=create_login))
    lead = db.get(Lead, lead_id)
    lead.member_id = member.id
    lead.status = "converted"
    db.commit()
    return MemberCreated(member=MemberOut.model_validate(member), login_id=login_id,
                         temp_password=temp)


# ---------------------------------------------------------------- staff attendance
def _staff_only(user: User) -> None:
    if user.role not in STAFF_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff only")


@router.post("/staff/attendance/check-in", response_model=StaffAttendanceOut)
def staff_check_in(user: User = Depends(current_user), db: Session = Depends(get_db)):
    _staff_only(user)
    today = gym_today(gym_of(db, user))
    row = db.scalar(select(StaffAttendance).where(StaffAttendance.user_id == user.id,
                                                  StaffAttendance.day == today))
    if row and row.check_in:
        raise HTTPException(status.HTTP_409_CONFLICT, "Already checked in today")
    if row is None:
        row = StaffAttendance(gym_id=user.gym_id, user_id=user.id, day=today)
        db.add(row)
    row.check_in = utcnow()
    row.status = "present"
    db.commit()
    return row


@router.post("/staff/attendance/check-out", response_model=StaffAttendanceOut)
def staff_check_out(user: User = Depends(current_user), db: Session = Depends(get_db)):
    _staff_only(user)
    today = gym_today(gym_of(db, user))
    row = db.scalar(select(StaffAttendance).where(StaffAttendance.user_id == user.id,
                                                  StaffAttendance.day == today))
    if row is None or row.check_in is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Check in first")
    row.check_out = utcnow()
    db.commit()
    return row


@router.post("/staff/attendance/mark", response_model=StaffAttendanceOut)
def mark_staff(body: StaffAttendanceMark, request: Request,
               user: User = Depends(require("staff:attendance")), db: Session = Depends(get_db)):
    staff = get_scoped_or_404(db, User, body.user_id, user)
    if staff.role not in STAFF_ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Not a staff member")
    row = db.scalar(select(StaffAttendance).where(StaffAttendance.user_id == staff.id,
                                                  StaffAttendance.day == body.day))
    if row is None:
        row = StaffAttendance(gym_id=user.gym_id, user_id=staff.id, day=body.day)
        db.add(row)
    row.status = body.status
    audit(db, request, user, "staff.attendance", "user", staff.id,
          {"day": str(body.day), "status": body.status})
    db.commit()
    return row


def _month_range(month: str) -> tuple[date, date]:
    y, m = map(int, month.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


@router.get("/staff/attendance", response_model=list[StaffAttendanceOut])
def staff_attendance(month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
                     user_id: int | None = None, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    from ..auth import effective_permissions
    _staff_only(user)
    if "staff:attendance" not in effective_permissions(user):
        user_id = user.id  # staff can only see their own
    a, b = _month_range(month)
    stmt = scoped(StaffAttendance, user).where(StaffAttendance.day >= a, StaffAttendance.day <= b)
    if user_id:
        stmt = stmt.where(StaffAttendance.user_id == user_id)
    return db.scalars(stmt.order_by(StaffAttendance.day, StaffAttendance.user_id)).all()


# ---------------------------------------------------------------- payroll
@router.put("/staff/{user_id}/salary", response_model=SalaryIn)
def set_salary(user_id: int, body: SalaryIn, request: Request,
               user: User = Depends(require("payroll:manage")), db: Session = Depends(get_db)):
    staff = get_scoped_or_404(db, User, user_id, user)
    if staff.role not in STAFF_ROLES or staff.role == "owner":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Salary applies to staff only")
    s = db.scalar(select(StaffSalary).where(StaffSalary.user_id == staff.id))
    if s is None:
        s = StaffSalary(gym_id=user.gym_id, user_id=staff.id, monthly_paise=0)
        db.add(s)
    before = s.monthly_paise
    s.monthly_paise = body.monthly_paise
    s.paid_leaves_per_month = body.paid_leaves_per_month
    audit(db, request, user, "salary.set", "user", staff.id,
          {"before": before, "after": body.monthly_paise})
    db.commit()
    return body


def working_days(month: str, weekly_off: list[int]) -> list[date]:
    a, b = _month_range(month)
    return [a + timedelta(days=i) for i in range((b - a).days + 1)
            if (a + timedelta(days=i)).weekday() not in weekly_off]


def compute_payroll(monthly: int, paid_leaves: int, days: list[date],
                    records: dict[date, str]) -> dict:
    wd = len(days)
    present = sum(1.0 if records.get(d) == "present" else 0.5 if records.get(d) == "half" else 0.0
                  for d in days)
    leave = float(sum(1 for d in days if records.get(d) == "leave"))
    payable = present + min(leave, paid_leaves)
    per_day = monthly / wd if wd else 0
    deductions = round(per_day * max(wd - payable, 0))
    return {"working_days": wd, "present_days": present, "leave_days": leave,
            "gross_paise": monthly, "deductions_paise": min(deductions, monthly)}


@router.post("/payroll/run", response_model=list[PayrollOut])
def run_payroll(body: PayrollRunIn, request: Request,
                user: User = Depends(require("payroll:manage")), db: Session = Depends(get_db)):
    gym = gym_of(db, user)
    today = gym_today(gym)
    a, _ = _month_range(body.month)
    if a > today:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Month is in the future")
    weekly_off = (gym.settings or {}).get("weekly_off", [])
    days = [d for d in working_days(body.month, weekly_off) if d <= today]
    out = []
    for sal in db.scalars(scoped(StaffSalary, user)):
        staff = db.get(User, sal.user_id)
        if not staff.active:
            continue
        recs = dict(db.execute(select(StaffAttendance.day, StaffAttendance.status).where(
            StaffAttendance.user_id == staff.id, StaffAttendance.day.in_(days))).all())
        calc = compute_payroll(sal.monthly_paise, sal.paid_leaves_per_month, days, recs)
        p = db.scalar(select(Payroll).where(Payroll.user_id == staff.id, Payroll.month == body.month))
        if p is not None and p.status == "paid":
            out.append(p)
            continue
        if p is None:
            p = Payroll(gym_id=user.gym_id, user_id=staff.id, month=body.month, bonus_paise=0,
                        net_paise=0, **calc)
            db.add(p)
        else:
            for k, v in calc.items():
                setattr(p, k, v)
        p.net_paise = p.gross_paise - p.deductions_paise + p.bonus_paise
        out.append(p)
    audit(db, request, user, "payroll.run", "payroll", None, {"month": body.month, "staff": len(out)})
    db.commit()
    return out


@router.get("/payroll", response_model=list[PayrollOut])
def list_payroll(month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
                 user: User = Depends(require("payroll:manage")), db: Session = Depends(get_db)):
    return db.scalars(scoped(Payroll, user).where(Payroll.month == month).order_by(Payroll.user_id)).all()


@router.put("/payroll/{payroll_id}", response_model=PayrollOut)
def adjust_payroll(payroll_id: int, body: PayrollAdjust, request: Request,
                   user: User = Depends(require("payroll:manage")), db: Session = Depends(get_db)):
    p = get_scoped_or_404(db, Payroll, payroll_id, user)
    if p.status == "paid":
        raise HTTPException(status.HTTP_409_CONFLICT, "Already paid")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    p.net_paise = max(p.gross_paise - p.deductions_paise + p.bonus_paise, 0)
    audit(db, request, user, "payroll.adjust", "payroll", p.id, body.model_dump(exclude_unset=True))
    db.commit()
    return p


@router.post("/payroll/{payroll_id}/pay", response_model=PayrollOut)
def pay_payroll(payroll_id: int, request: Request, user: User = Depends(require("payroll:manage")),
                db: Session = Depends(get_db)):
    p = get_scoped_or_404(db, Payroll, payroll_id, user, for_update=True)
    if p.status == "paid":
        raise HTTPException(status.HTTP_409_CONFLICT, "Already paid")
    p.status = "paid"
    p.paid_at = utcnow()
    audit(db, request, user, "payroll.pay", "payroll", p.id, {"net_paise": p.net_paise, "month": p.month})
    db.commit()
    return p


# ---------------------------------------------------------------- audit
@router.get("/audit", response_model=list[AuditOut])
def audit_log(entity: str | None = None, action: str | None = None,
              before_id: int | None = None, limit: int = Query(100, ge=1, le=500),
              user: User = Depends(require("audit:view")), db: Session = Depends(get_db)):
    stmt = select(AuditLog, User.name).outerjoin(User, User.id == AuditLog.actor_id).where(
        AuditLog.gym_id == user.gym_id)
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if action:
        stmt = stmt.where(AuditLog.action.like(f"{action}%"))
    if before_id:
        stmt = stmt.where(AuditLog.id < before_id)
    out = []
    for a, name in db.execute(stmt.order_by(AuditLog.id.desc()).limit(limit)):
        o = AuditOut.model_validate(a)
        o.actor_name = name
        out.append(o)
    return out


# ---------------------------------------------------------------- reports (Excel)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _xlsx(name: str, header: list[str], rows: list[list]) -> Response:
    wb = Workbook()
    ws = wb.active
    ws.title = name[:31]
    append_row(ws, header)
    for r in rows:
        append_row(ws, r)
    for i, h in enumerate(header, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, len(h) + 4)
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})


def _range(db: Session, user: User, start: date | None, end: date | None) -> tuple[date, date]:
    today = gym_today(gym_of(db, user))
    end = end or today
    start = start or end.replace(day=1)
    if start > end or (end - start).days > 400:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bad date range (max 400 days)")
    return start, end


@router.get("/reports/members.xlsx")
def report_members(user: User = Depends(require("reports:export")), db: Session = Depends(get_db)):
    today = gym_today(gym_of(db, user))
    rows = []
    for m in db.scalars(scoped(Member, user).where(Member.active.is_(True)).order_by(Member.name)):
        cur = member_svc.current_membership(db, m, today)
        plan = db.get(MembershipPlan, cur.membership_plan_id) if cur else None
        rows.append([m.name, m.phone, m.email, m.gender, m.join_date,
                     plan.name if plan else "", cur.end_date if cur else "",
                     (cur.end_date - today).days if cur else "",
                     cur.balance_paise / 100 if cur else 0])
    return _xlsx("members", ["Name", "Phone", "Email", "Gender", "Joined", "Plan", "Valid till",
                             "Days left", "Balance (₹)"], rows)


@router.get("/reports/payments.xlsx")
def report_payments(start: date | None = Query(None, alias="from"), end: date | None = Query(None, alias="to"),
                    user: User = Depends(require("reports:export")), db: Session = Depends(get_db)):
    start, end = _range(db, user, start, end)
    a, b = utc_bounds(gym_of(db, user), start, end + timedelta(days=1))
    rows = []
    for p, name, phone in db.execute(select(Payment, Member.name, Member.phone)
                                     .join(Member, Member.id == Payment.member_id)
                                     .where(Payment.gym_id == user.gym_id,
                                            Payment.status.in_((PaymentStatus.PAID, PaymentStatus.REFUNDED)),
                                            Payment.paid_at >= a, Payment.paid_at < b)
                                     .order_by(Payment.paid_at)):
        rows.append([p.invoice_no, p.paid_at.replace(tzinfo=None) if p.paid_at else "", name, phone,
                     p.method, p.amount_paise / 100, p.status, p.note])
    return _xlsx(f"payments-{start}-{end}", ["Invoice", "Paid at (UTC)", "Member", "Phone", "Method",
                                             "Amount (₹)", "Status", "Note"], rows)


@router.get("/reports/dues.xlsx")
def report_dues(user: User = Depends(require("reports:export")), db: Session = Depends(get_db)):
    rows = []
    for ms, name, phone, plan in db.execute(
            select(Membership, Member.name, Member.phone, MembershipPlan.name)
            .join(Member, Member.id == Membership.member_id)
            .join(MembershipPlan, MembershipPlan.id == Membership.membership_plan_id)
            .where(Membership.gym_id == user.gym_id, Member.active.is_(True),
                   Membership.status.in_(("pending_payment", "active", "frozen")),
                   Membership.amount_due_paise > Membership.paid_paise)):
        rows.append([name, phone, plan, ms.start_date, ms.end_date, ms.amount_due_paise / 100,
                     ms.paid_paise / 100, ms.balance_paise / 100])
    return _xlsx("dues", ["Member", "Phone", "Plan", "Start", "End", "Due (₹)", "Paid (₹)",
                          "Balance (₹)"], rows)


@router.get("/reports/checkins.xlsx")
def report_checkins(start: date | None = Query(None, alias="from"), end: date | None = Query(None, alias="to"),
                    user: User = Depends(require("reports:export")), db: Session = Depends(get_db)):
    start, end = _range(db, user, start, end)
    rows = [[c.day, c.at.replace(tzinfo=None), name, phone, c.method]
            for c, name, phone in db.execute(
                select(CheckIn, Member.name, Member.phone).join(Member, Member.id == CheckIn.member_id)
                .where(CheckIn.gym_id == user.gym_id, CheckIn.day >= start, CheckIn.day <= end)
                .order_by(CheckIn.at))]
    return _xlsx(f"checkins-{start}-{end}", ["Day", "Time (UTC)", "Member", "Phone", "Method"], rows)


@router.get("/reports/leads.xlsx")
def report_leads(user: User = Depends(require("reports:export")), db: Session = Depends(get_db)):
    rows = [[l.name, l.phone, l.source, l.interest, l.status, l.follow_up_on,
             l.created_at.replace(tzinfo=None) if l.created_at else "", l.notes]
            for l in db.scalars(scoped(Lead, user).order_by(Lead.id.desc()))]
    return _xlsx("leads", ["Name", "Phone", "Source", "Interest", "Status", "Follow up",
                           "Created", "Notes"], rows)


# ---------------------------------------------------------------- media (Cloudinary signed upload)
class MediaSignIn(BaseModel):
    kind: str = Field(pattern=r"^(member_photo|gym_logo)$")
    member_id: int | None = None


def _cloudinary() -> tuple[str, str, str]:
    url = get_settings().cloudinary_url
    if not url:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Media uploads are not configured")
    u = urlparse(url)
    return u.username or "", u.password or "", u.hostname or ""


@router.post("/media/sign", response_model=MediaSignOut)
def sign_upload(body: MediaSignIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Signed params so the app uploads straight to Cloudinary (the API never holds the file)."""
    from ..auth import effective_permissions
    perms = effective_permissions(user)
    if body.kind == "gym_logo":
        if "settings:manage" not in perms:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        public_id = "logo"
    else:
        if body.member_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "member_id is required")
        member = get_scoped_or_404(db, Member, body.member_id, user)
        if "members:edit" not in perms and member.user_id != user.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
        public_id = f"member-{member.id}"
    key, secret, cloud = _cloudinary()
    folder = f"liftline/gym-{user.gym_id}"
    ts = int(time.time())
    to_sign = f"folder={folder}&public_id={public_id}&timestamp={ts}"
    sig = hashlib.sha1((to_sign + secret).encode()).hexdigest()
    return MediaSignOut(upload_url=f"https://api.cloudinary.com/v1_1/{cloud}/image/upload",
                        api_key=key, timestamp=ts, signature=sig, folder=folder, public_id=public_id)


def is_trusted_media_url(url: str, gym_id: int) -> bool:
    """Only images uploaded to OUR Cloudinary account, in this gym's folder."""
    if not get_settings().cloudinary_url:
        return False
    _, _, cloud = _cloudinary()
    u = urlparse(url)
    return (u.scheme == "https" and u.hostname == "res.cloudinary.com"
            and u.path.startswith(f"/{cloud}/image/upload/")
            and f"/liftline/gym-{gym_id}/" in u.path)
