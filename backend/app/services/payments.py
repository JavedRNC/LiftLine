"""Payments. Provider behind a Strategy interface: offline (cash/upi/card) now, Razorpay in Phase 2."""
from abc import ABC, abstractmethod

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Gym, Membership, MembershipStatus, Payment, PaymentStatus, User, utcnow
from ..schemas import PaymentIn
from ..tenancy import get_scoped_or_404
from .memberships import transition


class PaymentProvider(ABC):
    name: str

    @abstractmethod
    def settle(self, payment: Payment, **kwargs) -> None:
        """Mark the payment paid, or raise. Must never trust client-side claims."""


class OfflineProvider(PaymentProvider):
    """Cash / UPI-to-QR / card swipe taken at the desk: staff attests receipt."""

    name = "offline"

    def settle(self, payment: Payment, **kwargs) -> None:
        payment.status = PaymentStatus.PAID
        payment.paid_at = utcnow()


# class RazorpayProvider(PaymentProvider): Phase 2 — create order, verify signature server-side.


def _next_invoice_no(db: Session, gym_id: int) -> str:
    gym = db.scalar(select(Gym).where(Gym.id == gym_id).with_for_update())  # serialise numbering
    gym.invoice_seq += 1
    return f"{gym.code.upper()}-{utcnow().year}-{gym.invoice_seq:05d}"


def take_offline_payment(db: Session, request: Request, actor: User, data: PaymentIn) -> Payment:
    ms = get_scoped_or_404(db, Membership, data.membership_id, actor, for_update=True)
    if ms.status != MembershipStatus.PENDING:
        raise HTTPException(status.HTTP_409_CONFLICT, "Membership is not awaiting payment")
    if data.amount_paise != ms.amount_due_paise:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Amount must equal the amount due ({ms.amount_due_paise} paise)")

    pay = Payment(gym_id=actor.gym_id, member_id=ms.member_id, membership_id=ms.id,
                  amount_paise=data.amount_paise, method=data.method, taken_by=actor.id)
    OfflineProvider().settle(pay)
    pay.invoice_no = _next_invoice_no(db, actor.gym_id)
    transition(ms, MembershipStatus.ACTIVE)
    db.add(pay)
    db.flush()
    audit(db, request, actor, "payment.take", "payment", pay.id,
          {"membership_id": ms.id, "amount_paise": pay.amount_paise, "method": pay.method,
           "invoice_no": pay.invoice_no})
    db.commit()
    return pay
