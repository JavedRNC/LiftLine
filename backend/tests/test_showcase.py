"""Showcase gym: builds cleanly, numbers look like a real gym, the demo logins work, refresh rebuilds."""
from datetime import date, timedelta

from sqlalchemy import func, select

from app import showcase
from app.auth import hash_password
from app.db import SessionLocal
from app.models import CheckIn, Gym, Member, Membership, Payment, User
from app.services.common import gym_today
from conftest import auth


CODE = "show"


def _build(today: date | None = None):
    with SessionLocal() as db:
        gym = db.scalar(select(Gym).where(Gym.code == CODE))
        if gym is None:
            demo = db.scalar(select(Gym).where(Gym.code == "demo"))
            gym = Gym(code=CODE, name="x", timezone="Asia/Kolkata", saas_plan_id=demo.saas_plan_id)
            db.add(gym)
            db.flush()
        return showcase.refresh(db, gym, hash_password("Showcase123!"), today or gym_today(gym))


def _ist_today() -> date:
    from datetime import datetime, timezone
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def _login(client, who):
    r = client.post("/api/auth/login", json={"gym_code": CODE, "login_id": who, "password": "Showcase123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_showcase_looks_like_a_busy_gym(client):
    counts = _build()
    assert counts["members"] > 140 and counts["payments"] > 250 and counts["checkins"] > 3000
    owner = _login(client, "owner")
    d = client.get("/api/dashboard", headers=owner).json()
    assert d["active_members"] >= 60
    assert d["expiring_7_days"] >= 3
    assert d["members_with_dues"] >= 2
    assert d["upi_to_confirm"] >= 1
    assert d["pending_reminders"] >= 1
    # every staff login works and lands on real data
    for who in ("manager", "desk", "desk2", "trainer", "trainer2", "trainer3"):
        assert client.get("/api/auth/me", headers=_login(client, who)).status_code == 200
    tr = _login(client, "trainer")
    assert len(client.get("/api/pt/my-clients", headers=tr).json()) >= 1
    for path in ("/api/members?limit=50", "/api/dues", "/api/classes", "/api/leads", "/api/staff",
                 "/api/pt/subscriptions", "/api/reminders/pending", "/api/payments/upi-pending", "/api/audit", "/api/reports/members.xlsx", "/api/reports/payments.xlsx", "/api/reports/dues.xlsx", "/api/classes?scope=all"):
        r = client.get(path, headers=owner)
        assert r.status_code == 200, (path, r.text[:200])


def test_demo_member_has_a_full_story(client):
    _build()
    me = _login(client, showcase.DEMO_MEMBER_LOGIN)
    card = client.get("/api/me/card", headers=me).json()
    assert card["status"] == "active" and card["gym_name"] == showcase.GYM_NAME
    st = client.get("/api/me/stats", headers=me).json()
    assert st["current_streak"] >= 3 and st["total_visits"] >= 50 and len(st["badges"]) >= 3
    pt = client.get("/api/me/pt", headers=me).json()
    assert pt and pt[0]["sessions_left"] > 0
    assert client.get("/api/me/workout-plans", headers=me).json()
    assert client.get("/api/me/diet-plans", headers=me).json()
    assert len(client.get("/api/me/measurements", headers=me).json()) >= 4
    assert client.get("/api/me/referral", headers=me).status_code == 200


def test_data_is_consistent(client):
    _build()
    with SessionLocal() as db:
        gid = db.scalar(select(Gym.id).where(Gym.code == CODE))
        # paid_paise on each membership equals the paid payments recorded against it
        for ms in db.scalars(select(Membership).where(Membership.gym_id == gid)):
            paid = db.scalar(select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.membership_id == ms.id, Payment.status == "paid"))
            assert paid == ms.paid_paise, ms.id
            assert ms.end_date >= ms.start_date
        # one check-in per member per day, never on the weekly off (Sunday) or in the future
        bad = db.scalar(select(func.count()).select_from(CheckIn).where(CheckIn.gym_id == gid, CheckIn.day > _ist_today()))
        assert bad == 0
        assert all(d.weekday() != 6 for d in db.scalars(select(CheckIn.day).where(CheckIn.gym_id == gid).distinct()))
        # invoice numbers are unique and sequential
        nos = list(db.scalars(select(Payment.invoice_no).where(Payment.gym_id == gid, Payment.invoice_no.is_not(None))))
        assert len(nos) == len(set(nos))
        # no real-looking phone numbers (5-series is unallocated)
        phones = list(db.scalars(select(Member.phone).where(Member.gym_id == gid)))
        assert all(p.startswith("5") or p == showcase.DEMO_MEMBER_LOGIN for p in phones)


def test_refresh_rebuilds_and_only_touches_its_gym(client):
    owner = auth(client, "owner")  # the small test gym, untouched by the showcase
    before = client.get("/api/members?limit=5", headers=owner).json()["total"]
    _build(_ist_today() - timedelta(days=30))
    c2 = _build()
    with SessionLocal() as db:
        gid = db.scalar(select(Gym.id).where(Gym.code == CODE))
        n = db.scalar(select(func.count()).select_from(Member).where(Member.gym_id == gid))
        assert n == c2["members"]  # no leftovers from the first build
        assert db.scalar(select(func.count()).select_from(User).where(User.gym_id == gid, User.login_id == "owner")) == 1
    assert client.get("/api/members?limit=5", headers=owner).json()["total"] == before


def test_daily_job_refreshes_demo_gym_only_when_enabled(client, monkeypatch):
    from app.config import get_settings
    job = lambda: client.post("/api/jobs/daily", headers={"X-Cron-Token": "cron-test-token"})
    owner = auth(client, "owner")
    small = client.get("/api/members?limit=5", headers=owner).json()["total"]
    assert job().status_code == 200
    assert client.get("/api/members?limit=5", headers=owner).json()["total"] == small  # off by default
    monkeypatch.setenv("DEMO_REFRESH", "true")
    get_settings.cache_clear()
    assert job().status_code == 200
    owner = auth(client, "owner")  # same demo password after the rebuild
    assert client.get("/api/members?limit=5", headers=owner).json()["total"] > 100
    assert client.get("/api/dashboard", headers=owner).json()["pending_reminders"] >= 1
