"""Referral rewards.

A new member can be signed up with an existing member's referral code. When the new member's
FIRST membership is FULLY paid, the referrer earns `referral_reward_days` free days
(gym setting, default 7, 0 = off). Abuse limits: exactly one reward per referred member (DB unique),
only for a real paid activation (not complimentary), and only if the referrer is still a member.
The days extend the referrer's latest live membership; if they have none, they are kept as credit
and added to the next plan they buy.
"""
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..models import Gym, Member, Membership, MembershipStatus as S, ReferralReward

DEFAULT_REWARD_DAYS = 7
LIVE = (S.ACTIVE, S.FROZEN, S.PENDING)


def reward_days(gym: Gym) -> int:
    return int((gym.settings or {}).get("referral_reward_days", DEFAULT_REWARD_DAYS))


def link_referrer(db: Session, gym: Gym, member: Member, code: str) -> None:
    referrer = db.scalar(select(Member).where(Member.gym_id == gym.id, Member.active.is_(True),
                                              Member.referral_code == code.strip().upper()))
    if referrer is None or referrer.id == member.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown referral code")
    member.referred_by_id = referrer.id


def maybe_reward(db: Session, ms: Membership) -> ReferralReward | None:
    """Call when `ms` has just become active through a real payment."""
    member = db.get(Member, ms.member_id)
    if member is None or member.referred_by_id is None or ms.paid_paise <= 0 \
            or ms.paid_paise < ms.amount_due_paise:
        return None
    gym = db.get(Gym, ms.gym_id)
    days = reward_days(gym)
    if days <= 0:
        return None
    if db.scalar(select(ReferralReward.id).where(ReferralReward.referred_id == member.id)):
        return None
    # only the referred member's first paid membership counts
    earlier_paid = db.scalar(select(func.count()).select_from(Membership).where(
        Membership.member_id == member.id, Membership.id != ms.id, Membership.paid_paise > 0))
    if earlier_paid:
        return None
    referrer = db.get(Member, member.referred_by_id)
    if referrer is None or not referrer.active or referrer.gym_id != gym.id:
        return None

    target = db.scalar(select(Membership).where(Membership.member_id == referrer.id,
                                                Membership.status.in_(LIVE))
                       .order_by(Membership.end_date.desc()).with_for_update())
    reward = ReferralReward(gym_id=gym.id, referrer_id=referrer.id, referred_id=member.id, days=days,
                            status="applied" if target else "credited",
                            applied_to_membership_id=target.id if target else None)
    if target:
        target.end_date = target.end_date + timedelta(days=days)
        target.note = f"{target.note + ' | ' if target.note else ''}+{days} referral days ({member.name})"[:500]
    else:
        referrer.bonus_days += days
    db.add(reward)
    db.flush()
    audit(db, None, None, "referral.reward", "member", referrer.id,
          {"referred_id": member.id, "days": days, "status": reward.status}, gym_id=gym.id)
    return reward


def summary(db: Session, gym: Gym, member: Member) -> dict:
    referred = db.scalars(select(Member).where(Member.referred_by_id == member.id)
                          .order_by(Member.id)).all()
    rewards = {r.referred_id: r for r in db.scalars(
        select(ReferralReward).where(ReferralReward.referrer_id == member.id))}
    days = reward_days(gym)
    return {
        "code": member.referral_code,
        "reward_days": days,
        "joined": len(referred),
        "rewarded": len(rewards),
        "days_earned": sum(r.days for r in rewards.values()),
        "credit_days": member.bonus_days,
        "referred": [{"id": m.id, "name": m.name, "rewarded": m.id in rewards} for m in referred],
        "share_message": (f"Join me at {gym.name}! Use my referral code {member.referral_code} "
                          f"when you sign up." + (f" I get {days} free days when you join 💪" if days else "")),
    }
