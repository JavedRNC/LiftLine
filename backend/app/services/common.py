from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from ..models import Gym, User


def gym_of(db: Session, user: User) -> Gym:
    return db.get(Gym, user.gym_id)


def gym_now(gym: Gym) -> datetime:
    return datetime.now(ZoneInfo(gym.timezone))


def gym_today(gym: Gym) -> date:
    return gym_now(gym).date()


def utc_bounds(gym: Gym, start_day: date, end_day_exclusive: date) -> tuple[datetime, datetime]:
    """UTC datetimes covering [start_day, end_day_exclusive) in the gym's local time."""
    tz = ZoneInfo(gym.timezone)
    a = datetime.combine(start_day, time.min, tz).astimezone(timezone.utc)
    b = datetime.combine(end_day_exclusive, time.min, tz).astimezone(timezone.utc)
    return a, b


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_day(d: date) -> date:
    return d + timedelta(days=1)
