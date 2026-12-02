"""Direct UPI payments (no payment gateway, no fees, no setup beyond the gym's UPI ID).

The app opens a standard `upi://pay` intent (Google Pay / PhonePe / Paytm / BHIM) or shows it as a
QR code with the amount filled in. UPI intents give no trustworthy confirmation back to us, so a
member's "I've paid" creates a *claim*; staff confirm it after seeing the money arrive.
"""
from urllib.parse import quote

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Gym, Member, Membership, MembershipStatus, Payment, PaymentStatus, User
from .payments import settle


def uri(gym: Gym, ms: Membership, amount_paise: int) -> str:
    params = {
        "pa": gym.upi_id,
        "pn": gym.name[:50],
        "am": f"{amount_paise / 100:.2f}",
        "cu": "INR",
        "tn": f"LiftLine {gym.code} membership {ms.id}"[:80],
    }
    return "upi://pay?" + "&".join(f"{k}={quote(str(v), safe='@.')}" for k, v in params.items())


def require_upi(gym: Gym) -> None:
    if not gym.upi_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "UPI payments are not set up for this gym")


def payable(ms: Membership) -> None:
    if ms.status not in (MembershipStatus.PENDING, MembershipStatus.ACTIVE, MembershipStatus.FROZEN) \
            or ms.balance_paise <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nothing due on this membership")


def claim(db: Session, request: Request, actor: User, gym: Gym, ms: Membership,
          amount_paise: int | None, reference: str | None) -> Payment:
    require_upi(gym)
    payable(ms)
    amount = amount_paise or ms.balance_paise
    if amount > ms.balance_paise:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Amount is more than the balance")
    open_claim = db.scalar(select(Payment.id).where(
        Payment.membership_id == ms.id, Payment.method == "upi",
        Payment.status == PaymentStatus.CREATED))
    if open_claim:
        raise HTTPException(status.HTTP_409_CONFLICT, "A UPI payment is already waiting for the gym to confirm")
    pay = Payment(gym_id=gym.id, member_id=ms.member_id, membership_id=ms.id, amount_paise=amount,
                  method="upi", status=PaymentStatus.CREATED,
                  note=f"Member says paid by UPI{' · ref ' + reference if reference else ''}")
    db.add(pay)
    db.flush()
    audit(db, request, actor, "payment.upi_claim", "payment", pay.id,
          {"membership_id": ms.id, "amount_paise": amount, "reference": reference})
    db.commit()
    return pay


def _open_claim(db: Session, actor: User, payment_id: int) -> Payment:
    pay = db.scalar(select(Payment).where(Payment.id == payment_id, Payment.gym_id == actor.gym_id)
                    .with_for_update())
    if pay is None or pay.method != "upi":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "UPI payment not found")
    if pay.status != PaymentStatus.CREATED:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Already {pay.status}")
    return pay


def confirm(db: Session, request: Request, actor: User, payment_id: int) -> Payment:
    pay = _open_claim(db, actor, payment_id)
    pay.taken_by = actor.id
    settle(db, pay)
    audit(db, request, actor, "payment.upi_confirm", "payment", pay.id,
          {"amount_paise": pay.amount_paise, "invoice_no": pay.invoice_no})
    db.commit()
    return pay


def reject(db: Session, request: Request, actor: User, payment_id: int, reason: str) -> Payment:
    pay = _open_claim(db, actor, payment_id)
    pay.status = PaymentStatus.FAILED
    pay.note = f"{pay.note} | Rejected: {reason}"[:200]
    audit(db, request, actor, "payment.upi_reject", "payment", pay.id, {"reason": reason})
    db.commit()
    return pay


def pending(db: Session, actor: User):
    from ..models import MembershipPlan
    return db.execute(
        select(Payment, Member, MembershipPlan.name)
        .join(Member, Member.id == Payment.member_id)
        .outerjoin(Membership, Membership.id == Payment.membership_id)
        .outerjoin(MembershipPlan, MembershipPlan.id == Membership.membership_plan_id)
        .where(Payment.gym_id == actor.gym_id, Payment.method == "upi",
               Payment.status == PaymentStatus.CREATED)
        .order_by(Payment.id)).all()
