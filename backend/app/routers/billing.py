"""Phase 2: membership lifecycle, dues, online payments, invoices, import, gym settings, reminders."""
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..auth import current_user, effective_permissions, require
from ..crypto import encrypt
from ..db import get_db
from ..models import (
    Gym, Member, Membership, MembershipPlan, MembershipStatus, Notification, Payment, User,
)
from ..schemas import (
    CancelIn, DueOut, FreezeIn, GymSettingsIn, GymSettingsOut, ImportResult, MembershipOut,
    PayLinkOut, PaymentOut, RazorpayOrderOut, RazorpayVerifyIn, RefundIn, ReminderOut,
    UpiClaimIn, UpiPendingOut, UpiRequestOut,
)
from ..services import importer, invoices, paylinks, upi
from ..services.razorpay import online_enabled as rzp_online
from ..services import memberships as ms_svc
from ..services import payments as pay_svc
from ..services import reminders as rem_svc
from ..services.common import gym_of, gym_today
from ..tenancy import get_scoped_or_404, scoped

router = APIRouter(tags=["billing"])


def _require_online(db: Session, user: User) -> None:
    if not rzp_online(gym_of(db, user)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Online payment is not set up for this gym — take the payment at the desk")


def _own_member(db: Session, user: User) -> Member | None:
    if user.role != "member":
        return None
    return db.scalar(scoped(Member, user).where(Member.user_id == user.id))


# ---------------------------------------------------------------- membership lifecycle
@router.post("/memberships/{ms_id}/freeze", response_model=MembershipOut)
def freeze(ms_id: int, body: FreezeIn, request: Request,
           user: User = Depends(require("memberships:manage")), db: Session = Depends(get_db)):
    return ms_svc.freeze(db, request, user, ms_id, body.days, body.from_date)


@router.post("/memberships/{ms_id}/unfreeze", response_model=MembershipOut)
def unfreeze(ms_id: int, request: Request, user: User = Depends(require("memberships:manage")),
             db: Session = Depends(get_db)):
    return ms_svc.unfreeze(db, request, user, ms_id)


@router.post("/memberships/{ms_id}/cancel", response_model=MembershipOut)
def cancel(ms_id: int, body: CancelIn, request: Request,
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    return ms_svc.cancel(db, request, user, ms_id, body.reason)


@router.get("/dues", response_model=list[DueOut])
def dues(user: User = Depends(require("payments:take")), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Membership, Member, MembershipPlan)
        .join(Member, Member.id == Membership.member_id)
        .join(MembershipPlan, MembershipPlan.id == Membership.membership_plan_id)
        .where(Membership.gym_id == user.gym_id, Member.active.is_(True),
               Membership.status.in_((MembershipStatus.PENDING, MembershipStatus.ACTIVE,
                                      MembershipStatus.FROZEN)),
               Membership.amount_due_paise > Membership.paid_paise)
        .order_by(Membership.created_at)).all()
    return [DueOut(membership=MembershipOut.model_validate(ms), member_name=m.name,
                   member_phone=m.phone, plan_name=p.name) for ms, m, p in rows]


@router.post("/memberships/{ms_id}/pay-link", response_model=PayLinkOut)
def pay_link(ms_id: int, request: Request, user: User = Depends(require("memberships:sell")),
             db: Session = Depends(get_db)):
    ms = get_scoped_or_404(db, Membership, ms_id, user)
    if ms.balance_paise <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nothing due on this membership")
    _require_online(db, user)
    tok, exp = paylinks.make_token("pay", user.gym_id, membership_id=ms.id)
    audit(db, request, user, "paylink.create", "membership", ms.id)
    db.commit()
    return PayLinkOut(url=paylinks.url_for(tok), expires_at=exp)


@router.post("/members/{member_id}/renew-link", response_model=PayLinkOut)
def renew_link(member_id: int, plan_id: int, request: Request,
               user: User = Depends(require("memberships:sell")), db: Session = Depends(get_db)):
    member = get_scoped_or_404(db, Member, member_id, user)
    get_scoped_or_404(db, MembershipPlan, plan_id, user)
    _require_online(db, user)
    tok, exp = paylinks.make_token("renew", user.gym_id, member_id=member.id, plan_id=plan_id)
    audit(db, request, user, "paylink.renew", "member", member.id, {"plan_id": plan_id})
    db.commit()
    return PayLinkOut(url=paylinks.url_for(tok), expires_at=exp)


# ---------------------------------------------------------------- payments
@router.post("/payments/{payment_id}/refund", response_model=PaymentOut)
def refund(payment_id: int, body: RefundIn, request: Request,
           user: User = Depends(require("payments:refund")), db: Session = Depends(get_db)):
    return pay_svc.refund(db, request, user, payment_id, body.reason)


@router.get("/payments/{payment_id}/invoice", response_class=HTMLResponse)
def invoice(payment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    pay = get_scoped_or_404(db, Payment, payment_id, user)
    if "payments:view" not in effective_permissions(user) and "payments:take" not in effective_permissions(user):
        me = _own_member(db, user)
        if me is None or me.id != pay.member_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Payment not found")
    return HTMLResponse(invoices.render(db, pay))


@router.get("/me/payments", response_model=list[PaymentOut])
def my_payments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    me = _own_member(db, user)
    if me is None:
        return []
    return db.scalars(scoped(Payment, user).where(Payment.member_id == me.id)
                      .order_by(Payment.id.desc()).limit(100)).all()


@router.get("/me/memberships", response_model=list[MembershipOut])
def my_memberships(user: User = Depends(current_user), db: Session = Depends(get_db)):
    me = _own_member(db, user)
    if me is None:
        return []
    return db.scalars(scoped(Membership, user).where(Membership.member_id == me.id)
                      .order_by(Membership.start_date.desc())).all()


@router.post("/memberships/{ms_id}/razorpay-order", response_model=RazorpayOrderOut)
def razorpay_order(ms_id: int, request: Request, user: User = Depends(current_user),
                   db: Session = Depends(get_db)):
    """Staff (payments:take) or the member who owns the membership can start an online payment."""
    ms = get_scoped_or_404(db, Membership, ms_id, user, for_update=True)
    if "payments:take" not in effective_permissions(user):
        me = _own_member(db, user)
        if me is None or me.id != ms.member_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    return pay_svc.start_online_payment(db, ms, actor=user, request=request)


@router.post("/payments/razorpay/verify", response_model=PaymentOut)
def razorpay_verify(body: RazorpayVerifyIn, request: Request, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    gym = gym_of(db, user)
    return pay_svc.verify_online_payment(db, gym, body.razorpay_order_id,
                                         body.razorpay_payment_id, body.razorpay_signature, request)


# ---------------------------------------------------------------- import
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/members/import/template")
def import_template(user: User = Depends(require("members:import")), db: Session = Depends(get_db)):
    names = list(db.scalars(scoped(MembershipPlan, user).where(MembershipPlan.active.is_(True))
                            .order_by(MembershipPlan.duration_days).with_only_columns(MembershipPlan.name)))
    return Response(importer.template_xlsx(names), media_type=XLSX,
                    headers={"Content-Disposition": 'attachment; filename="members-template.xlsx"'})


@router.post("/members/import")
def import_members(request: Request, file: UploadFile = File(...),
                         dry_run: bool = Query(False),
                         user: User = Depends(require("members:import")),
                         db: Session = Depends(get_db)):
    """dry_run=true -> JSON report only. Otherwise imports (all-or-nothing) and returns the
    credentials sheet. Any row error aborts the whole import with a 400 listing every error."""
    content = file.file.read(importer.MAX_BYTES + 1)  # sync endpoint: runs in the threadpool
    rows = importer.parse_rows(content)
    gym = gym_of(db, user)
    good, errors = importer.validate(db, gym, rows)
    if dry_run or errors:
        result = ImportResult(ok=not errors, rows=len(rows), errors=errors)
        if errors and not dry_run:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, result.model_dump())
        return result
    if not good:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No rows to import")
    data = importer.run_import(db, request, user, gym, good)
    return Response(data, media_type=XLSX, headers={
        "Content-Disposition": f'attachment; filename="{gym.code}-credentials.xlsx"',
        "X-Imported-Count": str(len(good))})


# ---------------------------------------------------------------- gym settings
def _settings_out(gym: Gym) -> GymSettingsOut:
    plan = gym.saas_plan
    return GymSettingsOut(
        code=gym.code, name=gym.name, phone=gym.phone, address=gym.address, logo_url=gym.logo_url,
        timezone=gym.timezone, currency=gym.currency, gstin=gym.gstin, gst_rate_bp=gym.gst_rate_bp,
        branding=gym.branding or {}, settings=gym.settings or {},
        razorpay_key_id=gym.razorpay_key_id,
        razorpay_configured=bool(gym.razorpay_key_id and gym.razorpay_key_secret_enc),
        razorpay_webhook_configured=bool(gym.razorpay_webhook_secret_enc),
        online_payments=rzp_online(gym),
        upi_id=gym.upi_id, upi_payments=bool(gym.upi_id),
        saas_plan=plan.code if plan else None, modules=list(plan.modules) if plan else [])


@router.get("/gym", response_model=GymSettingsOut)
def get_gym(user: User = Depends(current_user), db: Session = Depends(get_db)):
    gym = gym_of(db, user) if user.gym_id is not None else None
    if gym is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")
    out = _settings_out(gym)
    if "settings:manage" not in effective_permissions(user):
        out.razorpay_key_id = None  # members/staff only need branding & basics
    return out


@router.put("/gym", response_model=GymSettingsOut)
def update_gym(body: GymSettingsIn, request: Request,
               user: User = Depends(require("settings:manage")), db: Session = Depends(get_db)):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    gym = gym_of(db, user)
    changes = body.model_dump(exclude_unset=True)
    if "settings" in changes and changes["settings"] is not None:
        changes["settings"] = body.settings.model_dump(exclude_unset=True)
    if "branding" in changes and changes["branding"] is not None:
        changes["branding"] = {**(gym.branding or {}), **body.branding.model_dump(exclude_unset=True)}
    if "timezone" in changes:
        try:
            ZoneInfo(changes["timezone"])
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown timezone")
    if changes.get("settings") is not None:
        changes["settings"] = {**(gym.settings or {}), **changes["settings"]}
    secret = changes.pop("razorpay_key_secret", None)
    hook = changes.pop("razorpay_webhook_secret", None)
    for k, v in changes.items():
        setattr(gym, k, v)
    if secret:
        gym.razorpay_key_secret_enc = encrypt(secret)
    if hook:
        gym.razorpay_webhook_secret_enc = encrypt(hook)
    logged = {k: v for k, v in changes.items()}
    if secret:
        logged["razorpay_key_secret"] = "updated"
    if hook:
        logged["razorpay_webhook_secret"] = "updated"
    audit(db, request, user, "gym.settings", "gym", gym.id, {"changed": sorted(logged)})
    db.commit()
    return _settings_out(gym)


# ---------------------------------------------------------------- reminders
@router.post("/reminders/run")
def run_reminders(request: Request, user: User = Depends(require("reminders:send")),
                  db: Session = Depends(get_db)):
    r = rem_svc.run_for_gym(db, gym_of(db, user))
    audit(db, request, user, "reminders.run", "gym", user.gym_id, r)
    db.commit()
    return r


@router.get("/reminders/pending", response_model=list[ReminderOut])
def pending_reminders(day: date | None = None, user: User = Depends(require("reminders:send")),
                      db: Session = Depends(get_db)):
    day = day or gym_today(gym_of(db, user))
    rows = db.execute(select(Notification, Member).outerjoin(Member, Member.id == Notification.member_id)
                      .where(Notification.gym_id == user.gym_id, Notification.day == day)
                      .order_by(Notification.status.desc(), Notification.id)).all()
    out = []
    for n, m in rows:
        out.append(ReminderOut(
            id=n.id, member_id=n.member_id, member_name=m.name if m else None,
            phone=m.phone if m else None, kind=n.kind, channel=n.channel, status=n.status,
            day=n.day, message=n.message,
            whatsapp_url=rem_svc.wa_link(m.phone, n.message) if m and n.channel == "whatsapp_link" else None))
    return out


@router.post("/reminders/{notification_id}/sent", response_model=ReminderOut)
def mark_sent(notification_id: int, user: User = Depends(require("reminders:send")),
              db: Session = Depends(get_db)):
    n = get_scoped_or_404(db, Notification, notification_id, user)
    n.status = "sent"
    db.commit()
    m = db.get(Member, n.member_id) if n.member_id else None
    return ReminderOut(id=n.id, member_id=n.member_id, member_name=m.name if m else None,
                       phone=m.phone if m else None, kind=n.kind, channel=n.channel,
                       status=n.status, day=n.day, message=n.message)


# ---------------------------------------------------------------- member self-service links
@router.post("/me/memberships/{ms_id}/pay-link", response_model=PayLinkOut)
def my_pay_link(ms_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Lets the member app open the hosted payment page (no native Razorpay SDK needed)."""
    me = _own_member(db, user)
    ms = get_scoped_or_404(db, Membership, ms_id, user)
    if me is None or ms.member_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    if ms.balance_paise <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nothing due on this membership")
    if not rzp_online(gym_of(db, user)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Online payment is not available — please pay at the desk")
    tok, exp = paylinks.make_token("pay", user.gym_id, membership_id=ms.id, days=1)
    return PayLinkOut(url=paylinks.url_for(tok), expires_at=exp)


@router.post("/me/renew-link", response_model=PayLinkOut)
def my_renew_link(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    me = _own_member(db, user)
    if me is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No member profile for this login")
    plan = get_scoped_or_404(db, MembershipPlan, plan_id, user)
    if not plan.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Plan is not on sale")
    if not rzp_online(gym_of(db, user)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Online payment is not available — please renew at the desk")
    tok, exp = paylinks.make_token("renew", user.gym_id, member_id=me.id, plan_id=plan.id, days=1)
    return PayLinkOut(url=paylinks.url_for(tok), expires_at=exp)



# ---------------------------------------------------------------- direct UPI
def _membership_for_payer(db: Session, user: User, ms_id: int) -> Membership:
    """Staff who take payments, or the member who owns the membership."""
    ms = get_scoped_or_404(db, Membership, ms_id, user)
    if "payments:take" not in effective_permissions(user):
        me = _own_member(db, user)
        if me is None or me.id != ms.member_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    return ms


@router.get("/memberships/{ms_id}/upi", response_model=UpiRequestOut)
def upi_request(ms_id: int, amount_paise: int | None = Query(default=None, gt=0),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    ms = _membership_for_payer(db, user, ms_id)
    gym = gym_of(db, user)
    upi.require_upi(gym)
    upi.payable(ms)
    amount = min(amount_paise or ms.balance_paise, ms.balance_paise)
    return UpiRequestOut(uri=upi.uri(gym, ms, amount), upi_id=gym.upi_id, payee_name=gym.name,
                         amount_paise=amount, membership_id=ms.id)


@router.post("/me/memberships/{ms_id}/upi-claim", response_model=PaymentOut, status_code=201)
def upi_claim(ms_id: int, body: UpiClaimIn, request: Request, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    me = _own_member(db, user)
    ms = get_scoped_or_404(db, Membership, ms_id, user, for_update=True)
    if me is None or ms.member_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Membership not found")
    return upi.claim(db, request, user, gym_of(db, user), ms, body.amount_paise, body.reference)


@router.get("/payments/upi-pending", response_model=list[UpiPendingOut])
def upi_pending(user: User = Depends(require("payments:take")), db: Session = Depends(get_db)):
    return [UpiPendingOut(payment=PaymentOut.model_validate(p), member_name=m.name, member_phone=m.phone,
                          plan_name=plan, created_at=p.created_at)
            for p, m, plan in upi.pending(db, user)]


@router.post("/payments/{payment_id}/confirm", response_model=PaymentOut)
def upi_confirm(payment_id: int, request: Request, user: User = Depends(require("payments:take")),
                db: Session = Depends(get_db)):
    return upi.confirm(db, request, user, payment_id)


@router.post("/payments/{payment_id}/reject", response_model=PaymentOut)
def upi_reject(payment_id: int, body: RefundIn, request: Request,
               user: User = Depends(require("payments:take")), db: Session = Depends(get_db)):
    return upi.reject(db, request, user, payment_id, body.reason)
