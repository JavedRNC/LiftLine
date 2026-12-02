"""Visit stats, streaks and badges — computed from check-ins, nothing stored.

Streaks skip the gym's weekly off days (a Sunday off doesn't break a streak), and today not having
a visit yet doesn't break it either.
"""
from collections import Counter
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import CheckIn, Gym, Member

VISIT_BADGES = [(1, "first_visit", "First workout"), (10, "visits_10", "10 visits"),
                (25, "visits_25", "25 visits"), (50, "visits_50", "50 visits"),
                (100, "visits_100", "100 visits"), (250, "visits_250", "250 visits")]
STREAK_BADGES = [(7, "streak_7", "7-day streak"), (30, "streak_30", "30-day streak")]
EARLY_HOUR, EARLY_COUNT = 7, 5


def _connected(a: date, b: date, off: set[int]) -> bool:
    """True if every day strictly between a and b is a weekly off."""
    d = a + timedelta(days=1)
    while d < b:
        if d.weekday() not in off:
            return False
        d += timedelta(days=1)
    return True


def compute(days: list[date], times_local_hours: list[int], today: date, off: set[int]) -> dict:
    days = sorted(set(days))
    longest = run = 0
    prev = None
    for d in days:
        run = run + 1 if prev is not None and _connected(prev, d, off) else 1
        longest = max(longest, run)
        prev = d
    current = 0
    if days:
        last = days[-1]
        alive = last == today or _connected(last, today, off)
        current = run if alive else 0
    month_start = today.replace(day=1)
    per_month = Counter((d.year, d.month) for d in days)
    total = len(days)

    badges = []
    for n, key, title in VISIT_BADGES:
        if total >= n:
            badges.append({"key": key, "title": title, "earned_on": str(days[n - 1])})
    for n, key, title in STREAK_BADGES:
        if longest >= n:
            badges.append({"key": key, "title": title, "earned_on": None})
    if sum(1 for h in times_local_hours if h < EARLY_HOUR) >= EARLY_COUNT:
        badges.append({"key": "early_bird", "title": "Early bird", "earned_on": None})
    if per_month and max(per_month.values()) >= 12:
        badges.append({"key": "regular", "title": "12 visits in a month", "earned_on": None})

    nxt = next(((n, title) for n, _, title in VISIT_BADGES if total < n), None)
    return {
        "total_visits": total,
        "visits_this_month": sum(1 for d in days if d >= month_start),
        "current_streak": current,
        "longest_streak": longest,
        "last_visit": str(days[-1]) if days else None,
        "badges": badges,
        "next_badge": {"title": nxt[1], "progress": total, "target": nxt[0]} if nxt else None,
    }


def for_member(db: Session, gym: Gym, member: Member, today: date) -> dict:
    rows = db.execute(select(CheckIn.day, CheckIn.at).where(CheckIn.member_id == member.id)).all()
    tz = ZoneInfo(gym.timezone)
    hours = []
    for _, at in rows:
        if at is not None:
            at = at if at.tzinfo else at.replace(tzinfo=ZoneInfo("UTC"))
            hours.append(at.astimezone(tz).hour)
    off = set((gym.settings or {}).get("weekly_off", []))
    return compute([d for d, _ in rows], hours, today, off)
