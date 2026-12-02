"""Unauthenticated endpoints: payment-link pages, Razorpay webhook, scheduled daily job.
Each is protected by something other than a login: a signed link, an HMAC signature, or a token.
"""
import hmac
import json
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Gym, Member, Membership, MembershipPlan
from ..schemas import JobResult, PaymentOut, RazorpayOrderOut, RazorpayVerifyIn
from ..services import paylinks
from ..services import payments as pay_svc
from ..services import razorpay as rzp
from ..services import reminders as rem_svc
from ..services.memberships import create_membership

pages = APIRouter(include_in_schema=False)
api = APIRouter(tags=["public"])

NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY"}


def _resolve(db: Session, token: str) -> tuple[dict, Gym]:
    data = paylinks.parse_token(token)
    gym = db.get(Gym, data["gym"])
    if gym is None or gym.suspended:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This payment link is invalid or has expired")
    return data, gym


def _scoped(db: Session, model, obj_id: int | None, gym: Gym):
    obj = db.get(model, obj_id) if obj_id else None
    if obj is None or obj.gym_id != gym.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This payment link is invalid or has expired")
    return obj


def _membership_for(db: Session, data: dict, gym: Gym, *, create: bool) -> Membership | None:
    if data["typ"] == "pay":
        return _scoped(db, Membership, data.get("ms"), gym)
    member = _scoped(db, Member, data.get("mem"), gym)
    plan = _scoped(db, MembershipPlan, data.get("plan"), gym)
    pending = db.scalar(select(Membership).where(Membership.member_id == member.id,
                                                 Membership.membership_plan_id == plan.id,
                                                 Membership.status == "pending_payment"))
    if pending or not create:
        return pending
    return create_membership(db, gym, member, plan, allow_existing_pending=True,
                             note="renewal link")


@pages.get("/pay/{token}", response_class=HTMLResponse)
def pay_page(token: str, db: Session = Depends(get_db)):
    try:
        data, gym = _resolve(db, token)
    except HTTPException as e:
        return HTMLResponse(f"<h3 style='font-family:sans-serif;text-align:center;margin-top:20vh'>"
                            f"{e.detail}</h3>", status_code=404, headers=NO_STORE)
    ms = _membership_for(db, data, gym, create=False)
    if ms is not None:
        member = db.get(Member, ms.member_id)
        plan = db.get(MembershipPlan, ms.membership_plan_id)
        amount = ms.balance_paise
        period = f"{ms.start_date:%d %b %Y} – {ms.end_date:%d %b %Y}"
        payable = amount > 0 and ms.status in ("pending_payment", "active", "frozen")
        msg = "This membership is fully paid. Thank you!" if amount == 0 else "This membership can't be paid online."
    else:  # renew link, nothing created yet: show the price it will be
        member = _scoped(db, Member, data.get("mem"), gym)
        plan = _scoped(db, MembershipPlan, data.get("plan"), gym)
        first = db.scalar(select(Membership.id).where(Membership.member_id == member.id)) is None
        amount = plan.price_paise + (plan.joining_fee_paise if first else 0)
        period = f"{plan.duration_days} days"
        payable = plan.active and member.active
        msg = "This plan is no longer available. Please contact the gym."
    if payable and not rzp.online_enabled(gym):
        payable, msg = False, "Online payment is not available. Please pay at the gym's front desk."
    nonce = secrets.token_urlsafe(16)
    csp = ("default-src 'self'; "
           f"script-src 'nonce-{nonce}' https://checkout.razorpay.com https://*.razorpay.com; "
           "style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; "
           "connect-src 'self' https://*.razorpay.com; frame-src https://*.razorpay.com; "
           "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    return HTMLResponse(paylinks.render_page(
        token, gym_name=gym.name, member_name=member.name, plan_name=plan.name,
        amount_paise=amount, period=period, payable=payable, message=msg, nonce=nonce),
        headers={**NO_STORE, "Content-Security-Policy": csp, "X-Content-Type-Options": "nosniff"})


@api.post("/pay/{token}/order", response_model=RazorpayOrderOut)
def pay_order(token: str, request: Request, db: Session = Depends(get_db)):
    data, gym = _resolve(db, token)
    rzp.keys_for(gym)  # fail early (before creating anything) if online payments are off
    ms = _membership_for(db, data, gym, create=True)
    db.flush()
    ms = db.scalar(select(Membership).where(Membership.id == ms.id).with_for_update())
    return pay_svc.start_online_payment(db, ms, actor=None, request=request)


@api.post("/pay/{token}/verify", response_model=PaymentOut)
def pay_verify(token: str, body: RazorpayVerifyIn, request: Request, db: Session = Depends(get_db)):
    _, gym = _resolve(db, token)
    return pay_svc.verify_online_payment(db, gym, body.razorpay_order_id,
                                         body.razorpay_payment_id, body.razorpay_signature, request)


async def raw_body(request: Request) -> bytes:
    """Read the raw body asynchronously so the endpoint itself can stay sync (threadpool)."""
    return await request.body()


@api.post("/webhooks/razorpay/{gym_code}")
def razorpay_webhook(gym_code: str, body: bytes = Depends(raw_body),
                     x_razorpay_signature: str | None = Header(default=None),
                     db: Session = Depends(get_db)):
    gym = db.scalar(select(Gym).where(Gym.code == gym_code))
    if gym is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown gym")
    try:
        keys = rzp.keys_for(gym)
    except HTTPException:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Online payments not configured")
    if not rzp.verify_webhook(keys.webhook_secret, body, x_razorpay_signature):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad signature")
    try:
        event = json.loads(body)
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Bad JSON")
    return {"result": pay_svc.handle_webhook(db, gym, event)}


@api.post("/jobs/daily", response_model=JobResult)
def daily_job(x_cron_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    expected = get_settings().cron_token
    if not expected or not x_cron_token or not hmac.compare_digest(expected, x_cron_token):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad cron token")
    return rem_svc.run_all(db)
