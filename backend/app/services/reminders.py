"""Daily job: expire memberships, apply freezes, and queue/send reminders.

Without WhatsApp Business API credentials, reminders are queued as one-tap `wa.me` links that
front-desk staff send from their phone (GET /api/reminders/pending). With credentials they are
sent automatically through the Meta Cloud API.
"""
import logging
import re
from datetime import date, timedelta
from urllib.parse import quote

import httpx
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (
    Gym, Member, Membership, MembershipPlan, MembershipStatus as S, Notification,
)
from . import paylinks, razorpay
from .common import gym_today

log = logging.getLogger("liftline.reminders")

DEFAULT_DAYS_BEFORE = [7, 3, 1, 0]
DEFAULT_DAYS_AFTER = [1, 7]
TEMPLATES = {
    "expiry_soon": "Hi {name}, your {plan} membership at {gym} ends on {end}. "
                   "Renew in one tap: {link}",
    "expired": "Hi {name}, your {plan} membership at {gym} ended on {end}. "
               "We miss you! Renew here: {link}",
    "dues": "Hi {name}, a balance of {amount} is pending on your {plan} membership at {gym}. "
            "Pay here: {link}",
    "birthday": "Happy birthday {name}! 🎉 Wishing you a strong year ahead — team {gym}",
}
# Used when the gym has no online payments: no payment link, renew/pay at the desk.
TEMPLATES_OFFLINE = {
    "expiry_soon": "Hi {name}, your {plan} membership at {gym} ends on {end}. "
                   "Please renew at the front desk to keep training without a break.",
    "expired": "Hi {name}, your {plan} membership at {gym} ended on {end}. "
               "We miss you! Renew at the front desk anytime.",
    "dues": "Hi {name}, a balance of {amount} is pending on your {plan} membership at {gym}. "
            "Please clear it at the front desk.",
    "birthday": TEMPLATES["birthday"],
}


def whatsapp_number(phone: str) -> str:
    digits = "".join(c for c in phone if c.isdigit())
    return "91" + digits if len(digits) == 10 else digits


def wa_link(phone: str, message: str) -> str:
    return f"https://wa.me/{whatsapp_number(phone)}?text={quote(message)}"


def _template(gym: Gym, kind: str, online: bool) -> str:
    custom = (gym.settings or {}).get("templates", {}).get(kind)
    return custom or (TEMPLATES if online else TEMPLATES_OFFLINE)[kind]


def _upi_hint(gym: Gym, online: bool, text: str, kind: str) -> str:
    """Without a gateway, tell members they can also pay by UPI (default templates only)."""
    custom = (gym.settings or {}).get("templates", {}).get(kind)
    if online or custom or not gym.upi_id or kind == "birthday":
        return text
    return f"{text} You can also pay by UPI to {gym.upi_id} from the LiftLine app."


def _desk(gym: Gym) -> str:
    """What {link} becomes in a custom template when there is no online payment."""
    return f"call {gym.phone}" if gym.phone else "the front desk"


_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _fmt(tpl: str, **kw) -> str:
    """Fill {name}-style placeholders. Deliberately NOT str.format: owner-written templates must
    not reach attributes like {name.__class__}. Unknown placeholders are left as typed."""
    values = {k: str(v) for k, v in kw.items() if not k.startswith("_")}
    return _PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), tpl)


# ---------------------------------------------------------------- state upkeep
def upkeep(db: Session, gym: Gym, today: date) -> int:
    """Expire ended memberships, close stale unpaid ones, start/finish freezes. Returns count expired."""
    expired = 0
    # Unpaid sales whose whole period has passed: nothing paid -> cancelled; part paid -> expired
    # (the balance stays visible as dues). Otherwise they would block new sales forever.
    for ms in db.scalars(select(Membership).where(
            Membership.gym_id == gym.id, Membership.status == S.PENDING,
            Membership.end_date < today)):
        if ms.paid_paise == 0:
            ms.status = S.CANCELLED
            ms.note = f"{ms.note + ' | ' if ms.note else ''}Auto-cancelled: never paid"
        else:
            ms.status = S.EXPIRED
            expired += 1
    for ms in db.scalars(select(Membership).where(
            Membership.gym_id == gym.id, Membership.status.in_((S.ACTIVE, S.FROZEN)),
            Membership.end_date < today)):
        ms.status = S.EXPIRED
        expired += 1
    for ms in db.scalars(select(Membership).where(
            Membership.gym_id == gym.id, Membership.status == S.ACTIVE,
            Membership.frozen_from.is_not(None), Membership.frozen_from <= today,
            Membership.frozen_until >= today)):
        ms.status = S.FROZEN
    for ms in db.scalars(select(Membership).where(
            Membership.gym_id == gym.id, Membership.status == S.FROZEN,
            Membership.frozen_until < today)):
        ms.status = S.ACTIVE
        ms.frozen_from = ms.frozen_until = None
    return expired


# ---------------------------------------------------------------- building reminders
def _already(db: Session, member_id: int, kind: str, day: date) -> bool:
    return db.scalar(select(Notification.id).where(Notification.member_id == member_id,
                                                   Notification.kind == kind,
                                                   Notification.day == day)) is not None


def _has_later_membership(db: Session, ms: Membership) -> bool:
    return db.scalar(select(Membership.id).where(
        Membership.member_id == ms.member_id, Membership.id != ms.id,
        Membership.status.in_((S.PENDING, S.ACTIVE, S.FROZEN)),
        Membership.end_date > ms.end_date)) is not None


def build(db: Session, gym: Gym, today: date) -> list[Notification]:
    cfg = gym.settings or {}
    if cfg.get("reminders_enabled", True) is False:
        return []
    before = cfg.get("reminder_days_before", DEFAULT_DAYS_BEFORE)
    after = cfg.get("reminder_days_after", DEFAULT_DAYS_AFTER)
    channel = "whatsapp" if _wa_configured() else "whatsapp_link"
    online = razorpay.online_enabled(gym)
    out: list[Notification] = []

    def add(member: Member, kind: str, text: str):
        if _already(db, member.id, kind, today):
            return
        n = Notification(gym_id=gym.id, member_id=member.id, kind=kind, channel=channel,
                         day=today, message=text)
        db.add(n)
        out.append(n)

    # expiring soon / just expired -> renewal link for the same plan
    ends = [today + timedelta(days=d) for d in before] + [today - timedelta(days=d) for d in after]
    rows = db.execute(select(Membership, Member, MembershipPlan)
                      .join(Member, Member.id == Membership.member_id)
                      .join(MembershipPlan, MembershipPlan.id == Membership.membership_plan_id)
                      .where(Membership.gym_id == gym.id, Member.active.is_(True),
                             Membership.status.in_((S.ACTIVE, S.FROZEN, S.EXPIRED)),
                             Membership.end_date.in_(ends))).all()
    for ms, member, plan in rows:
        if _has_later_membership(db, ms):
            continue  # already renewed
        kind = "expiry_soon" if ms.end_date >= today else "expired"
        link = _desk(gym)
        if online and plan.active:
            tok, _ = paylinks.make_token("renew", gym.id, member_id=member.id, plan_id=plan.id)
            link = paylinks.url_for(tok)
        text = _upi_hint(gym, online, _fmt(_template(gym, kind, online and plan.active), _kind=kind,
                    name=member.name.split()[0], plan=plan.name, gym=gym.name,
                    end=ms.end_date.strftime("%d %b"), link=link), kind)
        add(member, kind, text)

    # dues: weekly nudge (every 7 days after the sale) while a balance remains
    rows = db.execute(select(Membership, Member, MembershipPlan)
                      .join(Member, Member.id == Membership.member_id)
                      .join(MembershipPlan, MembershipPlan.id == Membership.membership_plan_id)
                      .where(Membership.gym_id == gym.id, Member.active.is_(True),
                             Membership.status.in_((S.PENDING, S.ACTIVE, S.FROZEN)),
                             Membership.amount_due_paise > Membership.paid_paise)).all()
    for ms, member, plan in rows:
        created = ms.created_at.date() if ms.created_at else today
        age = (today - created).days
        if age <= 0 or age % 7:
            continue
        link = _desk(gym)
        if online:
            tok, _ = paylinks.make_token("pay", gym.id, membership_id=ms.id)
            link = paylinks.url_for(tok)
        text = _upi_hint(gym, online, _fmt(_template(gym, "dues", online), _kind="dues",
                                           name=member.name.split()[0], plan=plan.name, gym=gym.name,
                                           amount=paylinks.rupees(ms.balance_paise), link=link), "dues")
        add(member, "dues", text)

    # birthdays
    if cfg.get("birthday_wishes", True):
        for member in db.scalars(select(Member).where(
                Member.gym_id == gym.id, Member.active.is_(True), Member.dob.is_not(None),
                extract("month", Member.dob) == today.month,
                extract("day", Member.dob) == today.day)):
            add(member, "birthday", _fmt(_template(gym, "birthday", online), _kind="birthday",
                                         name=member.name.split()[0], gym=gym.name))
    db.flush()
    return out


# ---------------------------------------------------------------- WhatsApp Cloud API
def _wa_configured() -> bool:
    s = get_settings()
    return bool(s.whatsapp_token and s.whatsapp_phone_number_id)


def send_whatsapp(phone: str, text: str) -> str | None:
    """Send via Meta Cloud API using an approved template with one body parameter.
    Returns an error string, or None on success. Caller must not hold a DB connection."""
    s = get_settings()
    url = f"https://graph.facebook.com/v20.0/{s.whatsapp_phone_number_id}/messages"
    body = {
        "messaging_product": "whatsapp", "to": whatsapp_number(phone), "type": "template",
        "template": {"name": s.whatsapp_template, "language": {"code": s.whatsapp_template_lang},
                     "components": [{"type": "body",
                                     "parameters": [{"type": "text", "text": text[:1000]}]}]},
    }
    try:
        r = httpx.post(url, json=body, timeout=15,
                       headers={"Authorization": f"Bearer {s.whatsapp_token}"})
    except httpx.HTTPError as exc:
        return f"network: {type(exc).__name__}"
    if r.status_code >= 400:
        return f"http {r.status_code}"
    return None


def deliver(db: Session, notification_ids: list[int]) -> tuple[int, int]:
    """Send queued automatic WhatsApp notifications. Releases the DB around each HTTP call."""
    sent = failed = 0
    for nid in notification_ids:
        n = db.get(Notification, nid)
        if n is None or n.channel != "whatsapp" or n.status != "queued":
            continue
        phone = db.scalar(select(Member.phone).where(Member.id == n.member_id))
        text = n.message
        db.commit()  # release connection before the network call
        err = send_whatsapp(phone, text) if phone else "no phone"
        n = db.get(Notification, nid)
        n.status = "failed" if err else "sent"
        n.error = err
        db.commit()
        if err:
            failed += 1
            log.warning("whatsapp send failed for notification %s: %s", nid, err)
        else:
            sent += 1
    return sent, failed


def run_for_gym(db: Session, gym: Gym, today: date | None = None) -> dict:
    today = today or gym_today(gym)
    expired = upkeep(db, gym, today)
    from .pt import upkeep as pt_upkeep
    pt_upkeep(db, gym, today)
    queued = build(db, gym, today)
    ids = [n.id for n in queued]
    db.commit()
    sent, failed = deliver(db, ids) if _wa_configured() else (0, 0)
    return {"expired": expired, "queued": len(ids), "sent": sent, "failed": failed}


def run_all(db: Session) -> dict:
    total = {"gyms": 0, "expired": 0, "reminders_queued": 0, "reminders_sent": 0,
             "reminders_failed": 0}
    _refresh_showcase(db)
    gym_ids = list(db.scalars(select(Gym.id).where(Gym.suspended.is_(False))))
    for gid in gym_ids:
        gym = db.get(Gym, gid)
        try:
            r = run_for_gym(db, gym)
        except Exception:  # one bad gym must not stop the rest
            db.rollback()
            log.exception("daily job failed for gym %s", gid)
            continue
        total["gyms"] += 1
        total["expired"] += r["expired"]
        total["reminders_queued"] += r["queued"]
        total["reminders_sent"] += r["sent"]
        total["reminders_failed"] += r["failed"]
    return total


def _refresh_showcase(db: Session) -> None:
    """Demo servers only (SEED_DEMO + DEMO_REFRESH): rebuild the showcase gym so it never looks stale."""
    from ..config import get_settings
    s = get_settings()
    if not (s.seed_demo and s.demo_refresh and s.demo_password) or s.is_prod:
        return
    gym = db.scalar(select(Gym).where(Gym.code == "demo"))
    if gym is None:
        return
    from .. import showcase
    from ..auth import hash_password
    try:
        showcase.refresh(db, gym, hash_password(s.demo_password), gym_today(gym))
    except Exception:
        db.rollback()
        log.exception("showcase refresh failed")


def count_pending(db: Session, gym_id: int, day: date) -> int:
    return db.scalar(select(func.count()).select_from(Notification).where(
        Notification.gym_id == gym_id, Notification.day == day,
        Notification.status == "queued", Notification.channel == "whatsapp_link")) or 0
