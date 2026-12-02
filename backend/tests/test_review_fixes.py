"""Regression tests for the 2 Dec 2026 code/security review, plus direct UPI payments.
Each test is named after the issue it guards."""
import hashlib
import hmac
import io
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from openpyxl import load_workbook

from app.services import razorpay as rzp
from conftest import activate, auth, first_login, gym_today, new_member, plan_id

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def sell(client, h, mid, plan="Monthly", **extra):
    r = client.post("/api/memberships", headers=h,
                    json={"member_id": mid, "plan_id": plan_id(client, h, plan), **extra})
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- 1. Excel formula injection
def test_1_exports_never_contain_live_formulas(client, owner):
    evil = '=HYPERLINK("http://evil.example","Click")'
    new_member(client, owner, phone="9700000001", name=evil, create_login=False)
    for path in ("/api/reports/members.xlsx", "/api/reports/leads.xlsx"):
        if "leads" in path:
            client.post("/api/leads", headers=owner, json={"name": "+cmd|' /C calc'!A0", "phone": "9700000011"})
        ws = load_workbook(io.BytesIO(client.get(path, headers=owner).content)).active
        assert all(c.data_type != "f" for row in ws.iter_rows() for c in row)
    ws = load_workbook(io.BytesIO(client.get("/api/reports/members.xlsx", headers=owner).content)).active
    assert any(c.value == evil for c in ws["A"])  # kept as visible text


# ---------------------------------------------------------------- 2. staff privilege escalation
def test_2_staff_cannot_grant_more_than_they_have(client, owner):
    r = client.post("/api/staff", headers=owner, json={
        "login_id": "deskboss", "name": "D", "role": "front_desk", "permissions": ["staff:manage"]})
    h = first_login(client, "deskboss", r.json()["temp_password"])
    bad = client.post("/api/staff", headers=h, json={
        "login_id": "evil1", "name": "E", "role": "front_desk", "permissions": ["settings:manage"]})
    assert bad.status_code == 403
    as_manager = client.post("/api/staff", headers=h, json={"login_id": "evil2", "name": "E", "role": "manager"})
    assert as_manager.status_code == 403  # a manager's default permissions exceed theirs
    ok = client.post("/api/staff", headers=h, json={"login_id": "desk2", "name": "OK", "role": "front_desk"})
    assert ok.status_code == 201


# ---------------------------------------------------------------- 3. no blocking async endpoints
def test_3_heavy_endpoints_run_in_threadpool():
    import inspect
    from app.routers import billing, public
    assert not inspect.iscoroutinefunction(billing.import_members)
    assert not inspect.iscoroutinefunction(public.razorpay_webhook)


# ---------------------------------------------------------------- 4. rejoin after removal
def test_4_removed_member_can_rejoin_with_same_phone(client, owner):
    m = new_member(client, owner, phone="9700000002")
    client.delete(f"/api/members/{m['member']['id']}", headers=owner)
    again = client.post("/api/members", headers=owner, json={"name": "Back again", "phone": "9700000002"})
    assert again.status_code == 201
    first_login(client, "9700000002", again.json()["temp_password"])
    # the old login no longer works
    assert client.post("/api/auth/login", json={"gym_code": "demo", "login_id": "9700000002",
                                                 "password": m["temp_password"]}).status_code == 401


# ---------------------------------------------------------------- 5. stale unpaid memberships
def test_5_stale_unpaid_membership_is_closed_by_daily_job(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    sell(client, desk, mid, start_date=str(gym_today() - timedelta(days=60)))
    client.post("/api/jobs/daily", headers={"X-Cron-Token": "cron-test-token"})
    assert client.get(f"/api/members/{mid}/memberships", headers=desk).json()[0]["status"] == "cancelled"
    sell(client, desk, mid)  # no longer blocked


def test_5_front_desk_can_cancel_only_unpaid_sales(client, desk):
    a = new_member(client, desk, phone="9700000012")["member"]["id"]
    ms = sell(client, desk, a)
    assert client.post(f"/api/memberships/{ms['id']}/cancel", headers=desk,
                       json={"reason": "wrong plan"}).json()["status"] == "cancelled"
    paid = activate(client, desk, new_member(client, desk, phone="9700000013")["member"]["id"])["membership"]
    assert client.post(f"/api/memberships/{paid['id']}/cancel", headers=desk,
                       json={"reason": "no reason"}).status_code == 403


# ---------------------------------------------------------------- 6. settings validation & templates
def test_6_settings_are_type_checked(client, owner):
    for bad in ({"settings": {"reminder_days_before": ["x"]}},
                {"settings": {"weekly_off": [9]}},
                {"settings": {"templates": {"dues": "x" * 501}}},
                {"settings": {"templates": {"unknown": "hi"}}},
                {"logo_url": "javascript:alert(1)"},
                {"branding": {"x": "y"}},
                {"branding": {"primary_color": "red"}}):
        assert client.put("/api/gym", headers=owner, json=bad).status_code == 422, bad
    ok = client.put("/api/gym", headers=owner, json={
        "settings": {"weekly_off": [6]}, "branding": {"primary_color": "#E8590C"},
        "logo_url": "https://res.cloudinary.com/x/logo.png"})
    assert ok.status_code == 200
    s = ok.json()["settings"]
    assert s["weekly_off"] == [6]


def test_6_templates_cannot_reach_python_attributes(client, owner):
    client.put("/api/gym", headers=owner, json={"settings": {"templates": {
        "birthday": "{name.__class__.__mro__} {gym} {unknown}"}}})
    new_member(client, owner, phone="9700000006", dob=str(gym_today().replace(year=1990)), create_login=False)
    client.post("/api/reminders/run", headers=owner)
    msg = [p["message"] for p in client.get("/api/reminders/pending", headers=owner).json()
           if p["kind"] == "birthday"][0]
    assert msg == "{name.__class__.__mro__} Demo Fitness Club {unknown}"


# ---------------------------------------------------------------- 7. phone change
def test_7_phone_change_moves_login_and_rejects_duplicates(client, owner):
    m = new_member(client, owner, phone="9700000003")
    new_member(client, owner, phone="9700000004", create_login=False)
    assert client.put(f"/api/members/{m['member']['id']}", headers=owner,
                      json={"phone": "9700000004"}).status_code == 409
    assert client.put(f"/api/members/{m['member']['id']}", headers=owner,
                      json={"phone": "9700000099"}).status_code == 200
    login = lambda lid: client.post("/api/auth/login", json={  # noqa: E731
        "gym_code": "demo", "login_id": lid, "password": m["temp_password"]}).status_code
    assert login("9700000003") == 401 and login("9700000099") == 200


# ---------------------------------------------------------------- 9. overpayment is flagged
def test_9_overpayment_is_recorded_and_flagged(client, desk, owner, monkeypatch):
    client.put("/api/gym", headers=owner, json={"razorpay_key_id": "k", "razorpay_key_secret": "s"})
    n = iter(range(100))
    monkeypatch.setattr(rzp, "create_order", lambda *a, **k: {"id": f"order_{next(n)}"})
    mid = new_member(client, desk)["member"]["id"]
    ms = sell(client, desk, mid)
    o1 = client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=desk).json()
    client.post("/api/payments", headers=desk, json={"membership_id": ms["id"], "method": "cash", "amount_paise": 100})
    o2 = client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=desk).json()
    for o in (o1, o2):  # the member somehow completes both
        sig = hmac.new(b"s", f"{o['order_id']}|p{o['order_id']}".encode(), hashlib.sha256).hexdigest()
        assert client.post("/api/payments/razorpay/verify", headers=desk, json={
            "razorpay_order_id": o["order_id"], "razorpay_payment_id": f"p{o['order_id']}",
            "razorpay_signature": sig}).status_code == 200
    notes = [p["note"] or "" for p in client.get(f"/api/payments?member_id={mid}", headers=owner).json()]
    assert any("OVERPAID" in x for x in notes)
    assert any(a["action"] == "payment.overpaid" for a in client.get("/api/audit", headers=owner).json())


# ---------------------------------------------------------------- 10. duplicate check-in guard
def test_10_checkin_unique_per_member_per_day():
    from app.models import CheckIn
    names = {c.name for c in CheckIn.__table__.constraints}
    assert "uq_checkin_member_day" in names


# ---------------------------------------------------------------- 12. media URL must be ours
def test_12_photo_must_come_from_our_cloudinary_account(client, desk, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "cloudinary_url", "cloudinary://K:S@ourcloud")
    mid = new_member(client, desk)["member"]["id"]
    theirs = "https://res.cloudinary.com/attacker/image/upload/v1/liftline/gym-1/member-1.jpg"
    ours = "https://res.cloudinary.com/ourcloud/image/upload/v1/liftline/gym-1/member-1.jpg"
    assert client.put(f"/api/members/{mid}", headers=desk, json={"photo_url": theirs}).status_code == 400
    assert client.put(f"/api/members/{mid}", headers=desk, json={"photo_url": ours}).status_code == 200


# ---------------------------------------------------------------- 13. no pay links when offline
def test_13_staff_pay_links_refused_without_online_payments(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    ms = sell(client, desk, mid)
    assert client.post(f"/api/memberships/{ms['id']}/pay-link", headers=desk).status_code == 400
    assert client.post(f"/api/members/{mid}/renew-link?plan_id={plan_id(client, desk)}",
                       headers=desk).status_code == 400


def test_13_pay_page_has_strict_csp(client, desk, owner):
    client.put("/api/gym", headers=owner, json={"razorpay_key_id": "k", "razorpay_key_secret": "s"})
    ms = sell(client, desk, new_member(client, desk)["member"]["id"])
    token = client.post(f"/api/memberships/{ms['id']}/pay-link", headers=desk).json()["url"].rsplit("/", 1)[1]
    r = client.get(f"/pay/{token}")
    csp = r.headers["content-security-policy"]
    nonce = csp.split("'nonce-")[1].split("'")[0]
    assert "frame-ancestors 'none'" in csp and f'nonce="{nonce}"' in r.text
    assert "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]


# ---------------------------------------------------------------- 15. refund + invoice year
def test_15_full_refund_makes_membership_unpaid_again(client, owner):
    mid = new_member(client, owner)["member"]["id"]
    pay = activate(client, owner, mid)["payment"]
    client.post(f"/api/payments/{pay['id']}/refund", headers=owner, json={"reason": "duplicate"})
    assert client.get(f"/api/members/{mid}/memberships", headers=owner).json()[0]["status"] == "pending_payment"
    assert client.post("/api/checkins", headers=owner, json={"member_id": mid}).status_code == 409


def test_15_invoice_number_uses_gym_local_year(client, desk):
    pay = activate(client, desk, new_member(client, desk)["member"]["id"])["payment"]
    assert pay["invoice_no"].split("-")[1] == str(gym_today().year)


# ---------------------------------------------------------------- UPI (direct, no gateway)
@pytest.fixture
def upi_gym(client, owner):
    r = client.put("/api/gym", headers=owner, json={"upi_id": "ironzone@okaxis"})
    assert r.status_code == 200 and r.json()["upi_payments"] is True
    return "ironzone@okaxis"


def test_upi_id_validation(client, owner):
    for bad in ("not-a-vpa", "a@", "@bank", "x y@bank"):
        assert client.put("/api/gym", headers=owner, json={"upi_id": bad}).status_code == 422


def test_upi_request_uri_has_amount_and_payee(client, desk, upi_gym):
    ms = sell(client, desk, new_member(client, desk)["member"]["id"])
    r = client.get(f"/api/memberships/{ms['id']}/upi", headers=desk).json()
    u = urlparse(r["uri"])
    q = parse_qs(u.query)
    assert u.scheme == "upi" and u.netloc == "pay"
    assert q["pa"] == [upi_gym] and q["am"] == ["2000.00"] and q["cu"] == ["INR"]
    assert q["pn"] == ["Demo Fitness Club"]
    part = client.get(f"/api/memberships/{ms['id']}/upi?amount_paise=50000", headers=desk).json()
    assert parse_qs(urlparse(part["uri"]).query)["am"] == ["500.00"]


def test_upi_member_claim_then_staff_confirm(client, desk, owner, upi_gym):
    a = new_member(client, desk, phone="9700000021")
    ms = sell(client, desk, a["member"]["id"])
    h = first_login(client, "9700000021", a["temp_password"])
    assert client.get("/api/gym", headers=h).json()["upi_id"] == upi_gym
    assert client.get(f"/api/memberships/{ms['id']}/upi", headers=h).status_code == 200

    c = client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=h, json={"reference": "412345678901"})
    assert c.status_code == 201 and c.json()["status"] == "created"
    assert client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=h, json={}).status_code == 409
    # a claim does NOT activate anything by itself
    assert client.post("/api/checkins", headers=desk, json={"member_id": a["member"]["id"]}).status_code == 409

    assert client.get("/api/dashboard", headers=owner).json()["upi_to_confirm"] == 1
    pend = client.get("/api/payments/upi-pending", headers=desk).json()
    assert pend[0]["member_name"] == "Ravi Kumar" and "412345678901" in pend[0]["payment"]["note"]

    ok = client.post(f"/api/payments/{c.json()['id']}/confirm", headers=desk).json()
    assert ok["status"] == "paid" and ok["invoice_no"]
    assert client.post(f"/api/payments/{c.json()['id']}/confirm", headers=desk).status_code == 409
    assert client.post("/api/checkins", headers=desk, json={"member_id": a["member"]["id"]}).status_code == 201


def test_upi_reject_and_rules(client, desk, upi_gym):
    a = new_member(client, desk, phone="9700000022")
    ms = sell(client, desk, a["member"]["id"])
    h = first_login(client, "9700000022", a["temp_password"])
    assert client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=h,
                       json={"amount_paise": 10_000_000}).status_code == 400
    assert client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=h,
                       json={"reference": "bad ref!"}).status_code == 422
    c = client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=h, json={}).json()
    rej = client.post(f"/api/payments/{c['id']}/reject", headers=desk, json={"reason": "not received"})
    assert rej.json()["status"] == "failed"
    # can claim again after a rejection
    assert client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=h, json={}).status_code == 201
    # another member can't see or claim this membership
    b = new_member(client, desk, phone="9700000023")
    hb = first_login(client, "9700000023", b["temp_password"])
    assert client.get(f"/api/memberships/{ms['id']}/upi", headers=hb).status_code == 404
    assert client.post(f"/api/me/memberships/{ms['id']}/upi-claim", headers=hb, json={}).status_code == 404
    # members can't confirm their own claim
    assert client.post(f"/api/payments/{c['id']}/confirm", headers=h).status_code == 403


def test_upi_not_set_up(client, desk):
    ms = sell(client, desk, new_member(client, desk)["member"]["id"])
    assert client.get(f"/api/memberships/{ms['id']}/upi", headers=desk).status_code == 400


def test_upi_mentioned_in_offline_reminders(client, desk, upi_gym):
    mid = new_member(client, desk, phone="9700000031", name="Uma")["member"]["id"]
    ms = sell(client, desk, mid, plan="Day Pass", start_date=str(gym_today() + timedelta(days=3)))
    client.post("/api/payments", headers=desk, json={"membership_id": ms["id"], "method": "cash",
                                                      "amount_paise": ms["amount_due_paise"]})
    client.post("/api/reminders/run", headers=desk)
    msg = [p for p in client.get("/api/reminders/pending", headers=desk).json() if p["member_id"] == mid][0]["message"]
    assert "front desk" in msg and upi_gym in msg


def test_upi_trainer_cannot_confirm(client, desk, upi_gym):
    assert client.get("/api/payments/upi-pending", headers=auth(client, "trainer")).status_code == 403
