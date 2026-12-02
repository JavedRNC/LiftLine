"""Member identity: per-gym member number, ID-card codes, referral codes, and check-in QR codes.

Two QR kinds are accepted at the desk:
  liftline:m:<gym>:<member_id>:<YYYYMMDD>:<sig>  -- shown in the app; valid only on that gym-local
                                                   day, so an old screenshot stops working
  liftline:c:<gym>:<card_code>                   -- printed on the physical card; random and
                                                   reissuable if the card is lost
"""
import hashlib
import hmac
import secrets
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Gym, Member

REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


def new_card_code() -> str:
    return secrets.token_urlsafe(12)[:16]


def assign(db: Session, gym: Gym, member: Member) -> None:
    """Give a new member their number, card code and referral code. Call before commit."""
    locked = db.scalar(select(Gym).where(Gym.id == gym.id).with_for_update())
    locked.member_seq += 1
    member.member_no = locked.member_seq
    member.card_code = new_card_code()
    for _ in range(20):
        code = "".join(secrets.choice(REF_ALPHABET) for _ in range(6))
        if not db.scalar(select(Member.id).where(Member.gym_id == gym.id, Member.referral_code == code)):
            member.referral_code = code
            return
    raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Could not allocate a referral code")


def display_no(gym: Gym, member: Member) -> str:
    return f"{gym.code.upper()}-{member.member_no or member.id:05d}"


def _sig(gym_id: int, member_id: int, day: date) -> str:
    msg = f"qr:{gym_id}:{member_id}:{day:%Y%m%d}".encode()
    return hmac.new(get_settings().secret_key.encode(), msg, hashlib.sha256).hexdigest()[:12]


def daily_qr(gym: Gym, member: Member, day: date) -> str:
    return f"liftline:m:{gym.code}:{member.id}:{day:%Y%m%d}:{_sig(gym.id, member.id, day)}"


def card_qr(gym: Gym, member: Member) -> str:
    return f"liftline:c:{gym.code}:{member.card_code}"


def resolve_qr(db: Session, gym: Gym, payload: str, today: date) -> Member:
    """Return the member a scanned QR belongs to, or raise 400 with a reason staff can act on."""
    bad = HTTPException(status.HTTP_400_BAD_REQUEST, "Not a valid LiftLine member QR")
    parts = payload.strip().split(":")
    if len(parts) < 4 or parts[0] != "liftline":
        raise bad
    if parts[2] != gym.code:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This QR belongs to a different gym")
    if parts[1] == "m" and len(parts) == 6:
        try:
            member_id = int(parts[3])
        except ValueError:
            raise bad
        if parts[4] != f"{today:%Y%m%d}":
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                "This QR is from another day — ask the member to open the app again")
        if not hmac.compare_digest(parts[5], _sig(gym.id, member_id, today)):
            raise bad
        member = db.get(Member, member_id)
    elif parts[1] == "c" and len(parts) == 4:
        member = db.scalar(select(Member).where(Member.gym_id == gym.id, Member.card_code == parts[3]))
        if member is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "This card has been replaced or is not valid")
    else:
        raise bad
    if member is None or member.gym_id != gym.id:
        raise bad
    return member
