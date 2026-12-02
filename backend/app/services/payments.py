"""Payments.

Strategy: offline (cash/upi/card taken at the desk) and Razorpay (online) both end in `settle()`,
which is idempotent and is the ONLY place a payment becomes `paid`.
Part payments are allowed: a membership activates on its first payment unless the gym setting
`activate_on_partial` is False, in which case it activates when fully paid.
"""
from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import (
    Gym, Member, Membership, MembershipPlan, MembershipStatus, Payment, PaymentStatus, PTSubscription,
    User, utcnow,
)
from ..schemas import PaymentIn
from ..tenancy import get_scoped_or_404
from . import razorpay as rzp
from .common import gym_now
from .memberships import transition


def _next_invoice_no(db: Session, gym_id: int) -> str:
    gym = db.scalar(select(Gym).where(Gym.id == gym_id).with_for_update())  # serialise numbering
    gym.invoice_seq += 1
    return f"{gym.code.upper()}-{gym_now(gym).year}-{gym.invoice_seq:05d}"


def _activation_allowed(gym: Gym, ms: Membership) -> bool:
    if (gym.settings or {}).get("activate_on_partial", True):
        return ms.paid_paise > 0
    return ms.paid_paise >= ms.amount_due_paise


def settle(db: Session, payment: Payment, *, razorpay_payment_id: str | None = None) -> bool:
    """Mark paid exactly once. Returns False if it was already settled."""
    if payment.status == PaymentStatus.PAID:
        return False
    if payment.status not in (PaymentStatus.CREATED, PaymentStatus.FAILED):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Payment is {payment.status}")
    payment.status = PaymentStatus.PAID
    payment.paid_at = utcnow()
    if razorpay_payment_id:
        payment.razorpay_payment_id = razorpay_payment_id
    payment.invoice_no = _next_invoice_no(db, payment.gym_id)
    if payment.membership_id:
        ms = db.scalar(select(Membership).where(Membership.id == payment.membership_id)
                       .with_for_update())
        over = ms.paid_paise + payment.amount_paise - ms.amount_due_paise
        if over > 0:
            # Money already arrived (e.g. two online payments, or online + desk). Record it, but
            # flag it loudly so staff refund or adjust it.
            from .paylinks import rupees
            payment.note = f"{payment.note + ' | ' if payment.note else ''}OVERPAID by {rupees(over)} — refund or adjust"[:200]
            audit(db, None, None, "payment.overpaid", "payment", payment.id,
                  {"membership_id": ms.id, "over_paise": over}, gym_id=payment.gym_id)
        ms.paid_paise += payment.amount_paise
        gym = db.get(Gym, payment.gym_id)
        if ms.status == MembershipStatus.PENDING and _activation_allowed(gym, ms):
            transition(ms, MembershipStatus.ACTIVE)
        if ms.status in (MembershipStatus.ACTIVE, MembershipStatus.FROZEN) and ms.paid_paise >= ms.amount_due_paise:
            from .referrals import maybe_reward
            maybe_reward(db, ms)  # only once the referred member's first plan is FULLY paid
    elif payment.pt_subscription_id:
        sub = db.scalar(select(PTSubscription).where(PTSubscription.id == payment.pt_subscription_id)
                        .with_for_update())
        over = sub.paid_paise + payment.amount_paise - sub.amount_due_paise
        if over > 0:
            from .paylinks import rupees
            payment.note = f"{payment.note + ' | ' if payment.note else ''}OVERPAID by {rupees(over)} — refund or adjust"[:200]
            audit(db, None, None, "payment.overpaid", "payment", payment.id,
                  {"pt_subscription_id": sub.id, "over_paise": over}, gym_id=payment.gym_id)
        sub.paid_paise += payment.amount_paise
    return True


def _payable(ms: Membership) -> None:
    if ms.status not in (MembershipStatus.PENDING, MembershipStatus.ACTIVE, MembershipStatus.FROZEN):
        raise HTTPException(status.HTTP_409_CONFLICT, "Membership is not payable")
    if ms.balance_paise <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nothing due on this membership")


def take_offline_payment(db: Session, request: Request, actor: User, data: PaymentIn) -> Payment:
    if data.pt_subscription_id is not None:
        target = get_scoped_or_404(db, PTSubscription, data.pt_subscription_id, actor, for_update=True)
        if target.status == "cancelled" or target.balance_paise <= 0:
            raise HTTPException(status.HTTP_409_CONFLICT, "Nothing due on this PT package")
        link = {"pt_subscription_id": target.id}
    else:
        target = get_scoped_or_404(db, Membership, data.membership_id, actor, for_update=True)
        _payable(target)
        link = {"membership_id": target.id}
    if data.amount_paise > target.balance_paise:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Amount is more than the balance ({target.balance_paise} paise)")
    pay = Payment(gym_id=actor.gym_id, member_id=target.member_id, amount_paise=data.amount_paise,
                  method=data.method, taken_by=actor.id, note=data.note, **link)
    db.add(pay)
    db.flush()
    settle(db, pay)
    audit(db, request, actor, "payment.take", "payment", pay.id,
          {**link, "amount_paise": pay.amount_paise, "method": pay.method,
           "invoice_no": pay.invoice_no, "balance_after": target.balance_paise})
    db.commit()
    return pay


def refund(db: Session, request: Request, actor: User, payment_id: int, reason: str) -> Payment:
    pay = get_scoped_or_404(db, Payment, payment_id, actor, for_update=True)
    if pay.status != PaymentStatus.PAID:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a paid payment can be refunded")
    pay.status = PaymentStatus.REFUNDED
    pay.refunded_at = utcnow()
    pay.note = f"{pay.note + ' | ' if pay.note else ''}Refund: {reason}"[:200]
    if pay.membership_id:
        ms = db.scalar(select(Membership).where(Membership.id == pay.membership_id).with_for_update())
        ms.paid_paise = max(ms.paid_paise - pay.amount_paise, 0)
        # fully refunded -> back to unpaid, so the member can't keep checking in for free
        if ms.paid_paise == 0 and ms.amount_due_paise > 0 and ms.status in (
                MembershipStatus.ACTIVE, MembershipStatus.FROZEN):
            transition(ms, MembershipStatus.PENDING)
    elif pay.pt_subscription_id:
        sub = db.scalar(select(PTSubscription).where(PTSubscription.id == pay.pt_subscription_id)
                        .with_for_update())
        sub.paid_paise = max(sub.paid_paise - pay.amount_paise, 0)
    audit(db, request, actor, "payment.refund", "payment", pay.id,
          {"amount_paise": pay.amount_paise, "method": pay.method, "reason": reason})
    db.commit()
    return pay


# ---------------------------------------------------------------- Razorpay
ORDER_REUSE_WINDOW = timedelta(minutes=30)


def start_online_payment(db: Session, ms: Membership, *, actor: User | None,
                         request: Request | None) -> dict:
    """Create (or reuse) a Razorpay order for the full outstanding balance of `ms`.

    `ms` must have been loaded inside the caller's tenancy/ownership check.
    """
    _payable(ms)
    gym = db.get(Gym, ms.gym_id)
    keys = rzp.keys_for(gym)
    member = db.get(Member, ms.member_id)
    plan = db.get(MembershipPlan, ms.membership_plan_id)
    amount = ms.balance_paise

    existing = db.scalar(select(Payment).where(
        Payment.membership_id == ms.id, Payment.status == PaymentStatus.CREATED,
        Payment.method == "razorpay", Payment.amount_paise == amount,
        Payment.razorpay_order_id.is_not(None)).order_by(Payment.id.desc()))
    if existing and _aware(existing.created_at) > utcnow() - ORDER_REUSE_WINDOW:
        pay, order_id = existing, existing.razorpay_order_id
    else:
        # older unpaid orders for a different amount are superseded (still settle-able if the
        # member actually completes one — settle() then flags the overpayment)
        for old in db.scalars(select(Payment).where(
                Payment.membership_id == ms.id, Payment.status == PaymentStatus.CREATED,
                Payment.method == "razorpay")):
            old.status = PaymentStatus.FAILED
            old.note = "superseded by a newer order"
        pay = Payment(gym_id=gym.id, member_id=member.id, membership_id=ms.id,
                      amount_paise=amount, method="razorpay",
                      taken_by=actor.id if actor else None)
        db.add(pay)
        db.flush()
        pay_id = pay.id
        db.commit()  # release the DB connection before the external HTTP call
        order = rzp.create_order(keys, amount, f"pay-{pay_id}",
                                 {"gym_id": str(gym.id), "payment_id": str(pay_id)})
        pay = db.get(Payment, pay_id)
        pay.razorpay_order_id = order["id"]
        order_id = order["id"]
        audit(db, request, actor, "payment.order", "payment", pay.id,
              {"order_id": order_id, "amount_paise": amount}, gym_id=gym.id)
        db.commit()

    return {"order_id": order_id, "amount_paise": amount, "currency": "INR",
            "key_id": keys.key_id, "payment_id": pay.id, "name": gym.name,
            "description": f"{plan.name} membership",
            "prefill_name": member.name, "prefill_contact": member.phone}


def verify_online_payment(db: Session, gym: Gym, order_id: str, payment_id: str,
                          signature: str, request: Request | None) -> Payment:
    pay = db.scalar(select(Payment).where(Payment.gym_id == gym.id,
                                          Payment.razorpay_order_id == order_id).with_for_update())
    if pay is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Payment not found")
    keys = rzp.keys_for(gym)
    if not rzp.verify_checkout(keys, order_id, payment_id, signature):
        audit(db, request, None, "payment.bad_signature", "payment", pay.id,
              {"order_id": order_id}, gym_id=gym.id)
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Payment verification failed")
    if settle(db, pay, razorpay_payment_id=payment_id):
        audit(db, request, None, "payment.online", "payment", pay.id,
              {"order_id": order_id, "amount_paise": pay.amount_paise,
               "invoice_no": pay.invoice_no}, gym_id=gym.id)
    db.commit()
    return pay


def handle_webhook(db: Session, gym: Gym, event: dict) -> str:
    kind = event.get("event", "")
    entity = (event.get("payload", {}).get("payment", {}) or {}).get("entity", {}) or {}
    order_id = entity.get("order_id")
    if not order_id:
        return "ignored"
    pay = db.scalar(select(Payment).where(Payment.gym_id == gym.id,
                                          Payment.razorpay_order_id == order_id).with_for_update())
    if pay is None:
        return "unknown_order"
    if kind in ("payment.captured", "order.paid"):
        if entity.get("amount") is not None and int(entity["amount"]) != pay.amount_paise:
            audit(db, None, None, "payment.amount_mismatch", "payment", pay.id,
                  {"expected": pay.amount_paise, "got": entity.get("amount")}, gym_id=gym.id)
            db.commit()
            return "amount_mismatch"
        if settle(db, pay, razorpay_payment_id=entity.get("id")):
            audit(db, None, None, "payment.webhook_paid", "payment", pay.id,
                  {"order_id": order_id, "invoice_no": pay.invoice_no}, gym_id=gym.id)
        db.commit()
        return "paid"
    if kind == "payment.failed" and pay.status == PaymentStatus.CREATED:
        pay.status = PaymentStatus.FAILED
        db.commit()
        return "failed"
    return "ignored"


def _aware(dt):
    from datetime import timezone
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt
