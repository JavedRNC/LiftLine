"""Bulk-import members from one Excel sheet and return a credentials sheet.

Columns (header row, any order, case-insensitive):
  name*, phone*, plan*, start_date*, email, gender, dob, paid_amount, payment_method
`plan` must match a plan name. `paid_amount` is in rupees. Imported members are existing members,
so no joining fee is charged. Temp passwords use bcrypt cost 8 (system-generated).
"""
import io
import re
from datetime import date, datetime

from fastapi import HTTPException, Request, status
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import generate_temp_password, hash_password
from ..models import Gym, Member, MembershipPlan, Payment, User
from ..xlsx import append_row
from . import identity
from .memberships import create_membership
from .payments import settle

MAX_ROWS = 2000
MAX_SCAN_ROWS = 5000  # physical rows read, including blank ones
MAX_BYTES = 2 * 1024 * 1024
REQUIRED = ("name", "phone", "plan", "start_date")
OPTIONAL = ("email", "gender", "dob", "paid_amount", "payment_method")
PHONE_RE = re.compile(r"^\+?[0-9]{10,13}$")


def template_xlsx(plan_names: list[str]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "members"
    ws.append(list(REQUIRED + OPTIONAL))
    ws.append(["Ravi Kumar", "9876543210", plan_names[0] if plan_names else "Monthly",
               date.today().strftime("%d-%m-%Y"), "", "male", "", 1500, "cash"])
    info = wb.create_sheet("plans")
    info.append(["Valid plan names"])
    for n in plan_names:
        info.append([n])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _date(v) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d.%m.%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"bad date '{s}' (use DD-MM-YYYY)")


def _phone(v) -> str:
    s = re.sub(r"[\s\-()]", "", str(v or "")).removesuffix(".0")
    if s.startswith("+91"):
        s = s[3:]
    elif len(s) == 12 and s.startswith("91"):
        s = s[2:]
    if not PHONE_RE.match(s):
        raise ValueError(f"bad phone '{v}'")
    return s


def parse_rows(content: bytes) -> list[dict]:
    if len(content) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File too large (max 2 MB)")
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Not a valid .xlsx file")
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True, max_row=MAX_SCAN_ROWS)
    header = next(rows, None)
    if not header:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The sheet is empty")
    cols = {str(h).strip().lower().replace(" ", "_"): i for i, h in enumerate(header) if h}
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Missing column(s): {', '.join(missing)}")
    out = []
    for n, row in enumerate(rows, start=2):
        if row is None or all(v in (None, "") for v in row):
            continue
        rec = {"_row": n}
        for c in REQUIRED + OPTIONAL:
            rec[c] = row[cols[c]] if c in cols and cols[c] < len(row) else None
        out.append(rec)
        if len(out) > MAX_ROWS:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Too many rows (max {MAX_ROWS})")
    wb.close()
    return out


def validate(db: Session, gym: Gym, rows: list[dict]) -> tuple[list[dict], list[dict]]:
    plans = {p.name.strip().lower(): p for p in db.scalars(
        select(MembershipPlan).where(MembershipPlan.gym_id == gym.id, MembershipPlan.active.is_(True)))}
    existing_phones = set(db.scalars(select(Member.phone).where(Member.gym_id == gym.id,
                                                                Member.active.is_(True))))
    existing_logins = set(db.scalars(select(User.login_id).where(User.gym_id == gym.id)))
    seen: set[str] = set()
    good, errors = [], []
    for r in rows:
        try:
            name = str(r["name"] or "").strip()
            if not name:
                raise ValueError("name is empty")
            phone = _phone(r["phone"])
            if phone in existing_phones or phone in existing_logins:
                raise ValueError(f"phone {phone} already exists in this gym")
            if phone in seen:
                raise ValueError(f"phone {phone} appears twice in the file")
            plan = plans.get(str(r["plan"] or "").strip().lower())
            if plan is None:
                raise ValueError(f"unknown plan '{r['plan']}'")
            start = _date(r["start_date"])
            if start is None:
                raise ValueError("start_date is empty")
            paid = r["paid_amount"]
            paid_paise = int(round(float(paid) * 100)) if paid not in (None, "") else 0
            if paid_paise < 0 or paid_paise > plan.price_paise:
                raise ValueError("paid_amount must be between 0 and the plan price")
            method = str(r["payment_method"] or "cash").strip().lower()
            if method not in ("cash", "upi", "card"):
                raise ValueError("payment_method must be cash, upi or card")
            gender = (str(r["gender"]).strip().lower() if r["gender"] else None)
            if gender and gender not in ("male", "female", "other"):
                raise ValueError("gender must be male, female or other")
            seen.add(phone)
            good.append({"row": r["_row"], "name": name[:120], "phone": phone, "plan": plan,
                         "start": start, "email": (str(r["email"]).strip() or None) if r["email"] else None,
                         "gender": gender, "dob": _date(r["dob"]), "paid": paid_paise,
                         "method": method})
        except (ValueError, TypeError) as exc:
            errors.append({"row": r["_row"], "error": str(exc)})

    limit = gym.saas_plan.max_members if gym.saas_plan else None
    if limit is not None and len(existing_phones) + len(good) > limit:
        errors.append({"row": 0, "error": f"Import would exceed the plan's member limit ({limit})"})
    return good, errors


def run_import(db: Session, request: Request, actor: User, gym: Gym,
               good: list[dict]) -> bytes:
    # Hash first, with no DB transaction open (CPU-heavy on small hosts).
    db.rollback()
    for g in good:
        g["temp"] = generate_temp_password()
        g["hash"] = hash_password(g["temp"], temp=True)

    gym = db.get(Gym, gym.id)
    creds = Workbook()
    ws = creds.active
    ws.title = "credentials"
    append_row(ws, ["name", "phone", "gym_code", "login_id", "temp_password", "plan", "valid_till",
                    "balance_due"])
    for g in good:
        member = Member(gym_id=gym.id, name=g["name"], phone=g["phone"], email=g["email"],
                        gender=g["gender"], dob=g["dob"], join_date=g["start"])
        db.add(member)
        db.flush()
        identity.assign(db, gym, member)
        u = User(gym_id=gym.id, login_id=g["phone"], name=g["name"], role="member",
                 password_hash=g["hash"], must_change_password=True)
        db.add(u)
        db.flush()
        member.user_id = u.id
        ms = create_membership(db, gym, member, g["plan"], start_date=g["start"],
                               charge_joining_fee=False, note="imported")
        if g["paid"]:
            pay = Payment(gym_id=gym.id, member_id=member.id, membership_id=ms.id,
                          amount_paise=g["paid"], method=g["method"], taken_by=actor.id,
                          note="imported")
            db.add(pay)
            db.flush()
            settle(db, pay)
        append_row(ws, [g["name"], g["phone"], gym.code, g["phone"], g["temp"], g["plan"].name,
                        ms.end_date.strftime("%d-%m-%Y"), ms.balance_paise / 100])
    audit(db, request, actor, "member.import", "member", None, {"count": len(good)})
    db.commit()
    buf = io.BytesIO()
    creds.save(buf)
    return buf.getvalue()


def active_member_count(db: Session, gym_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Member)
                     .where(Member.gym_id == gym_id, Member.active.is_(True)))
