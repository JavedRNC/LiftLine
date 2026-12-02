"""ID cards, streaks/badges, referrals, PT packages — including the ways they could be abused."""
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from app import db as dbmod
from app.models import PTSession
from app.services.identity import daily_qr
from app.services.stats import compute
from conftest import activate, auth, first_login, gym_today, new_member, plan_id


def member_login(client, h, phone, paid=True, **extra):
    created = new_member(client, h, phone=phone, name=f"M {phone[-3:]}", **extra)
    if paid:
        activate(client, h, created["member"]["id"])
    return created, first_login(client, phone, created["temp_password"])


# ================================================================= ID card
def test_card_numbers_are_per_gym_and_sequential(client, owner):
    a = new_member(client, owner, phone="9500000001", create_login=False)["member"]
    b = new_member(client, owner, phone="9500000002", create_login=False)["member"]
    assert b["member_no"] == a["member_no"] + 1


def test_member_card_and_daily_qr_checkin(client, desk):
    created, h = member_login(client, desk, "9500000003")
    card = client.get("/api/me/card", headers=h).json()
    assert card["status"] == "active" and card["qr_kind"] == "daily" and card["plan_name"] == "Monthly"
    assert card["member_no"].startswith("DEMO-") and card["qr_valid_on"] == str(gym_today())
    r = client.post("/api/checkins", headers=desk, json={"qr": card["qr"]})
    assert r.status_code == 201 and r.json()["method"] == "qr"


def test_stale_or_forged_app_qr_is_rejected(client, desk):
    created, h = member_login(client, desk, "9500000004")
    mid = created["member"]["id"]
    from app.models import Gym, Member
    with dbmod.SessionLocal() as s:
        gym = s.query(Gym).filter_by(code="demo").one()
        member = s.get(Member, mid)
        yesterday = daily_qr(gym, member, gym_today() - timedelta(days=1))
    r = client.post("/api/checkins", headers=desk, json={"qr": yesterday})
    assert r.status_code == 400 and "another day" in r.json()["detail"]
    today_qr = client.get("/api/me/card", headers=h).json()["qr"]
    forged_other = today_qr.replace(f":{mid}:", f":{mid + 1}:")  # someone else's id, same signature
    assert client.post("/api/checkins", headers=desk, json={"qr": forged_other}).status_code == 400
    assert client.post("/api/checkins", headers=desk, json={"qr": "liftline:member:demo:1"}).status_code == 400
    assert client.post("/api/checkins", headers=desk, json={"qr": today_qr.replace(":demo:", ":other:")}).status_code == 400


def test_printed_card_checkin_and_reissue(client, desk, owner):
    created, _ = member_login(client, desk, "9500000005")
    mid = created["member"]["id"]
    cards = client.post("/api/cards", headers=owner, json={"member_ids": [mid]}).json()
    assert len(cards) == 1 and cards[0]["qr_kind"] == "card"
    old_qr = cards[0]["qr"]
    new = client.post(f"/api/members/{mid}/card/reissue", headers=owner).json()
    assert new["qr"] != old_qr
    r = client.post("/api/checkins", headers=desk, json={"qr": old_qr})
    assert r.status_code == 400 and "replaced" in r.json()["detail"]
    assert client.post("/api/checkins", headers=desk, json={"qr": new["qr"]}).status_code == 201


def test_card_endpoints_permissions(client, desk):
    created, h = member_login(client, desk, "9500000006")
    assert client.post("/api/cards", headers=h, json={}).status_code == 403
    assert client.post("/api/cards", headers=auth(client, "trainer"), json={}).status_code == 403
    assert client.get("/api/me/card", headers=desk).status_code == 404  # staff have no member card
    assert client.post("/api/checkins", headers=desk, json={}).status_code == 422
    assert client.post("/api/checkins", headers=desk, json={"member_id": 1, "qr": "x"}).status_code == 422


def test_expired_member_card_says_expired(client, desk):
    created = new_member(client, desk, phone="9500000007")
    ms = client.post("/api/memberships", headers=desk, json={
        "member_id": created["member"]["id"], "plan_id": plan_id(client, desk, "Day Pass"),
        "start_date": str(gym_today() - timedelta(days=5))}).json()
    client.post("/api/payments", headers=desk, json={"membership_id": ms["id"], "method": "cash",
                                                      "amount_paise": ms["amount_due_paise"]})
    h = first_login(client, "9500000007", created["temp_password"])
    card = client.get("/api/me/card", headers=h).json()
    assert card["status"] == "expired" and card["valid_till"] == str(gym_today() - timedelta(days=5))


# ================================================================= streaks & badges
def test_streak_math_with_weekly_off():
    mon = date(2026, 11, 2)  # a Monday
    days = [mon + timedelta(days=i) for i in range(6)]  # Mon..Sat, Sunday off
    days += [mon + timedelta(days=7), mon + timedelta(days=8)]  # next Mon, Tue
    out = compute(days, [6, 6, 6, 6, 6, 10, 10, 10], today=mon + timedelta(days=9), off={6})
    assert out["current_streak"] == 8 and out["longest_streak"] == 8  # Sunday didn't break it
    assert {"first_visit", "early_bird", "streak_7"} <= {b["key"] for b in out["badges"]}
    broken = compute(days, [], today=mon + timedelta(days=11), off={6})  # missed Wed
    assert broken["current_streak"] == 0 and broken["longest_streak"] == 8
    no_off = compute(days, [], today=mon + timedelta(days=9), off=set())
    assert no_off["longest_streak"] == 6
    assert compute([], [], today=mon, off=set())["next_badge"] == {"title": "First workout", "progress": 0, "target": 1}


def test_member_stats_endpoint(client, desk, owner):
    created, h = member_login(client, desk, "9500000008")
    client.post("/api/checkins", headers=desk, json={"member_id": created["member"]["id"]})
    me = client.get("/api/me/stats", headers=h).json()
    assert me["total_visits"] == 1 and me["current_streak"] == 1 and me["badges"][0]["key"] == "first_visit"
    assert client.get(f"/api/members/{created['member']['id']}/stats", headers=owner).json()["total_visits"] == 1
    # another member cannot read it
    _, other = member_login(client, desk, "9500000009")
    assert client.get(f"/api/members/{created['member']['id']}/stats", headers=other).status_code == 403


# ================================================================= referrals
def test_referral_reward_only_after_referred_pays(client, desk):
    ref, ref_h = member_login(client, desk, "9500000010")
    code = client.get("/api/me/referral", headers=ref_h).json()["code"]
    before = client.get(f"/api/members/{ref['member']['id']}/memberships", headers=desk).json()[0]["end_date"]

    friend = client.post("/api/members", headers=desk, json={
        "name": "Friend", "phone": "9500000011", "referral_code": code.lower()}).json()
    fid = friend["member"]["id"]
    # signed up but not paid: no reward yet
    ms = client.post("/api/memberships", headers=desk, json={"member_id": fid, "plan_id": plan_id(client, desk)}).json()
    assert client.get("/api/me/referral", headers=ref_h).json()["rewarded"] == 0
    client.post("/api/payments", headers=desk, json={"membership_id": ms["id"], "method": "cash", "amount_paise": 100})
    assert client.get("/api/me/referral", headers=ref_h).json()["rewarded"] == 0  # a token part payment isn't enough
    client.post("/api/payments", headers=desk, json={"membership_id": ms["id"], "method": "cash",
                                                      "amount_paise": ms["amount_due_paise"] - 100})

    summary = client.get("/api/me/referral", headers=ref_h).json()
    assert summary["joined"] == 1 and summary["rewarded"] == 1 and summary["days_earned"] == 7
    after = client.get(f"/api/members/{ref['member']['id']}/memberships", headers=desk).json()[0]["end_date"]
    assert date.fromisoformat(after) - date.fromisoformat(before) == timedelta(days=7)

    # renewing later never rewards twice
    activate(client, desk, fid, plan="Monthly")
    assert client.get("/api/me/referral", headers=ref_h).json()["days_earned"] == 7
    by = client.get(f"/api/members/{fid}/referral", headers=desk).json()["referred_by"]
    assert by["id"] == ref["member"]["id"]


def test_referral_credit_when_referrer_has_no_plan(client, desk):
    ref = new_member(client, desk, phone="9500000012")  # never bought anything
    h = first_login(client, "9500000012", ref["temp_password"])
    code = client.get("/api/me/referral", headers=h).json()["code"]
    friend = client.post("/api/members", headers=desk, json={"name": "F2", "phone": "9500000013", "referral_code": code}).json()
    activate(client, desk, friend["member"]["id"])
    assert client.get("/api/me/referral", headers=h).json()["credit_days"] == 7
    ms = client.post("/api/memberships", headers=desk, json={
        "member_id": ref["member"]["id"], "plan_id": plan_id(client, desk)}).json()
    assert date.fromisoformat(ms["end_date"]) == gym_today() + timedelta(days=29 + 7)
    assert "referral bonus" in ms["note"]
    assert client.get("/api/me/referral", headers=h).json()["credit_days"] == 0


def test_referral_abuse_cases(client, desk, owner):
    assert client.post("/api/members", headers=desk, json={
        "name": "X", "phone": "9500000014", "referral_code": "NOPE99"}).status_code == 400
    ref, ref_h = member_login(client, desk, "9500000015")
    code = client.get("/api/me/referral", headers=ref_h).json()["code"]
    # complimentary (100% discount) plan does not trigger a reward
    f = client.post("/api/members", headers=desk, json={"name": "Free", "phone": "9500000016", "referral_code": code}).json()
    client.post("/api/memberships", headers=owner, json={
        "member_id": f["member"]["id"], "plan_id": plan_id(client, owner), "discount_paise": 200000})
    assert client.get("/api/me/referral", headers=ref_h).json()["rewarded"] == 0
    # reward switched off by the gym
    client.put("/api/gym", headers=owner, json={"settings": {"referral_reward_days": 0}})
    g = client.post("/api/members", headers=desk, json={"name": "G", "phone": "9500000017", "referral_code": code}).json()
    activate(client, desk, g["member"]["id"])
    assert client.get("/api/me/referral", headers=ref_h).json()["rewarded"] == 0
    # removed referrer's code no longer works
    client.delete(f"/api/members/{ref['member']['id']}", headers=owner)
    assert client.post("/api/members", headers=desk, json={
        "name": "H", "phone": "9500000018", "referral_code": code}).status_code == 400


# ================================================================= PT packages
@pytest.fixture
def pt(client, owner):
    pkg = client.post("/api/pt/packages", headers=owner, json={
        "name": "PT 12", "sessions": 3, "validity_days": 30, "price_paise": 600000}).json()
    trainer_id = next(s["id"] for s in client.get("/api/staff", headers=owner).json() if s["login_id"] == "trainer")
    return pkg, trainer_id


def test_pt_sell_pay_and_trainer_marks_sessions(client, desk, owner, pt):
    pkg, trainer_id = pt
    created, mh = member_login(client, desk, "9500000020")
    sub = client.post("/api/pt/subscriptions", headers=desk, json={
        "member_id": created["member"]["id"], "package_id": pkg["id"], "trainer_id": trainer_id}).json()
    assert sub["sessions_left"] == 3 and sub["balance_paise"] == 600000 and sub["trainer_name"] == "Demo Trainer"
    th = auth(client, "trainer")
    r = client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=th)
    assert r.status_code == 409 and "not paid" in r.json()["detail"]

    pay = client.post("/api/payments", headers=desk, json={
        "pt_subscription_id": sub["id"], "method": "upi", "amount_paise": 300000})
    assert pay.status_code == 201 and pay.json()["pt_subscription_id"] == sub["id"]
    assert "Personal training" in client.get(f"/api/payments/{pay.json()['id']}/invoice", headers=desk).text

    assert [c["id"] for c in client.get("/api/pt/my-clients", headers=th).json()] == [sub["id"]]
    s1 = client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=th, json={"notes": "legs"})
    assert s1.status_code == 201
    again = client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=th)
    assert again.status_code == 409 and "30 minutes" in again.json()["detail"]  # double tap

    mine = client.get("/api/me/pt", headers=mh).json()[0]
    assert mine["sessions_used"] == 1 and mine["sessions_left"] == 2
    assert len(client.get(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=mh).json()) == 1


def test_pt_completion_undo_and_expiry(client, desk, owner, pt):
    pkg, trainer_id = pt
    created, _ = member_login(client, desk, "9500000021")
    sub = client.post("/api/pt/subscriptions", headers=owner, json={
        "member_id": created["member"]["id"], "package_id": pkg["id"], "trainer_id": trainer_id,
        "discount_paise": 600000}).json()  # free package: usable immediately
    th = auth(client, "trainer")
    for _ in range(3):
        r = client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=th)
        assert r.status_code == 201
        with dbmod.SessionLocal() as s:  # move past the double-tap guard
            s.execute(update(PTSession).values(at=datetime.now(timezone.utc) - timedelta(hours=1)))
            s.commit()
    done = client.get(f"/api/pt/subscriptions?member_id={created['member']['id']}", headers=owner).json()[0]
    assert done["status"] == "completed" and done["sessions_left"] == 0
    assert client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=th).status_code == 409

    last = client.get(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=th).json()[0]
    undone = client.delete(f"/api/pt/sessions/{last['id']}", headers=th).json()
    assert undone["status"] == "active" and undone["sessions_left"] == 1

    # validity passes -> expired by the daily job
    from app.models import PTSubscription
    with dbmod.SessionLocal() as s:
        s.execute(update(PTSubscription).values(end_date=gym_today() - timedelta(days=1)))
        s.commit()
    client.post("/api/jobs/daily", headers={"X-Cron-Token": "cron-test-token"})
    assert client.get(f"/api/pt/subscriptions?member_id={created['member']['id']}", headers=owner).json()[0]["status"] == "expired"


def test_pt_abuse_cases(client, desk, owner, pt):
    pkg, trainer_id = pt
    created, mh = member_login(client, desk, "9500000022")
    other, oh = member_login(client, desk, "9500000023")
    sub = client.post("/api/pt/subscriptions", headers=desk, json={
        "member_id": created["member"]["id"], "package_id": pkg["id"]}).json()  # no trainer
    client.post("/api/payments", headers=desk, json={"pt_subscription_id": sub["id"], "method": "cash", "amount_paise": 600000})
    # the trainer isn't this client's trainer
    assert client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=auth(client, "trainer")).status_code == 403
    # members can't tick their own sessions or see someone else's
    assert client.post(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=mh).status_code == 403
    assert client.get(f"/api/pt/subscriptions/{sub['id']}/sessions", headers=oh).status_code == 404
    # desk can't discount, can't overpay, can't cancel a paid package
    assert client.post("/api/pt/subscriptions", headers=desk, json={
        "member_id": created["member"]["id"], "package_id": pkg["id"], "discount_paise": 1}).status_code == 403
    assert client.post("/api/payments", headers=desk, json={
        "pt_subscription_id": sub["id"], "method": "cash", "amount_paise": 1}).status_code == 409
    assert client.post(f"/api/pt/subscriptions/{sub['id']}/cancel", headers=desk, json={"reason": "changed mind"}).status_code == 403
    # trainer can't sell, members can't create packages
    assert client.post("/api/pt/subscriptions", headers=auth(client, "trainer"), json={
        "member_id": created["member"]["id"], "package_id": pkg["id"]}).status_code == 403
    assert client.post("/api/pt/packages", headers=mh, json={
        "name": "x", "sessions": 1, "validity_days": 1, "price_paise": 0}).status_code == 403
    # payment must name exactly one target
    assert client.post("/api/payments", headers=desk, json={
        "membership_id": 1, "pt_subscription_id": sub["id"], "method": "cash", "amount_paise": 1}).status_code == 422
    # refund reduces the package's paid amount
    pay = client.get(f"/api/payments?member_id={created['member']['id']}", headers=owner).json()
    pt_pay = next(p for p in pay if p["pt_subscription_id"] == sub["id"])
    client.post(f"/api/payments/{pt_pay['id']}/refund", headers=owner, json={"reason": "unhappy"})
    assert client.get(f"/api/pt/subscriptions?member_id={created['member']['id']}", headers=owner).json()[0]["paid_paise"] == 0


def test_pt_trainer_lists_only_own(client, owner, pt):
    pkg, trainer_id = pt
    r = client.post("/api/staff", headers=owner, json={"login_id": "trainer9", "name": "T9", "role": "trainer"})
    t9 = first_login(client, "trainer9", r.json()["temp_password"])
    created, _ = member_login(client, owner, "9500000024")
    client.post("/api/pt/subscriptions", headers=owner, json={
        "member_id": created["member"]["id"], "package_id": pkg["id"], "trainer_id": trainer_id})
    assert client.get("/api/pt/my-clients", headers=t9).json() == []
    assert client.get("/api/pt/subscriptions", headers=t9).json() == []
