"""Phase 2: part payments, discounts, freeze/cancel, refunds, invoices, Razorpay, pay links."""
import hashlib
import hmac
import json
from datetime import timedelta

import pytest

from app.services import razorpay as rzp
from app.services.invoices import gst_split, words_inr
from conftest import activate, auth, first_login, gym_today, new_member, plan_id

KEY_ID, KEY_SECRET, HOOK_SECRET = "rzp_test_abc", "sk_test_secret_123", "whsec_test_456"


def sell(client, h, mid, plan="Monthly", **extra):
    r = client.post("/api/memberships", headers=h,
                    json={"member_id": mid, "plan_id": plan_id(client, h, plan), **extra})
    assert r.status_code == 201, r.text
    return r.json()


def pay(client, h, ms_id, amount, method="cash"):
    return client.post("/api/payments", headers=h,
                       json={"membership_id": ms_id, "method": method, "amount_paise": amount})


# ---------------------------------------------------------------- part payments & dues
def test_part_payment_activates_and_tracks_dues(client, desk, owner):
    mid = new_member(client, desk)["member"]["id"]
    ms = sell(client, desk, mid)
    assert pay(client, desk, ms["id"], 50000).status_code == 201

    detail = client.get(f"/api/members/{mid}", headers=desk).json()["current_membership"]
    assert detail["status"] == "active" and detail["balance_paise"] == ms["amount_due_paise"] - 50000

    dues = client.get("/api/dues", headers=desk).json()
    assert [d["membership"]["id"] for d in dues] == [ms["id"]]
    d = client.get("/api/dashboard", headers=owner).json()
    assert d["dues_paise"] == ms["amount_due_paise"] - 50000 and d["members_with_dues"] == 1

    assert pay(client, desk, ms["id"], ms["amount_due_paise"] - 50000).status_code == 201
    assert client.get("/api/dues", headers=desk).json() == []


def test_activate_only_when_fully_paid_setting(client, owner):
    assert client.put("/api/gym", headers=owner,
                      json={"settings": {"activate_on_partial": False}}).status_code == 200
    mid = new_member(client, owner)["member"]["id"]
    ms = sell(client, owner, mid)
    pay(client, owner, ms["id"], 1000)
    assert client.post("/api/checkins", headers=owner, json={"member_id": mid}).status_code == 409
    pay(client, owner, ms["id"], ms["amount_due_paise"] - 1000)
    assert client.post("/api/checkins", headers=owner, json={"member_id": mid}).status_code == 201


# ---------------------------------------------------------------- discounts
def test_discount_needs_permission_and_full_discount_is_complimentary(client, desk, owner):
    mid = new_member(client, desk)["member"]["id"]
    r = client.post("/api/memberships", headers=desk, json={
        "member_id": mid, "plan_id": plan_id(client, desk), "discount_paise": 100})
    assert r.status_code == 403
    ms = sell(client, owner, mid, discount_paise=200000, note="staff family")
    assert ms["amount_due_paise"] == 0 and ms["status"] == "active"
    too_much = client.post("/api/memberships", headers=owner, json={
        "member_id": new_member(client, owner, phone="9123400000")["member"]["id"],
        "plan_id": plan_id(client, owner), "discount_paise": 10_000_000})
    assert too_much.status_code == 400


# ---------------------------------------------------------------- freeze / cancel
@pytest.fixture
def freezable_plan(client, owner):
    r = client.post("/api/plans", headers=owner, json={
        "name": "Monthly Flex", "duration_days": 30, "price_paise": 180000, "max_freeze_days": 10})
    return r.json()["id"]


def test_freeze_blocks_checkin_extends_end_and_unfreeze_returns_days(client, owner, freezable_plan):
    mid = new_member(client, owner)["member"]["id"]
    ms = client.post("/api/memberships", headers=owner,
                     json={"member_id": mid, "plan_id": freezable_plan}).json()
    pay(client, owner, ms["id"], ms["amount_due_paise"])

    assert client.post(f"/api/memberships/{ms['id']}/freeze", headers=owner,
                       json={"days": 11}).status_code == 400  # over the plan limit
    f = client.post(f"/api/memberships/{ms['id']}/freeze", headers=owner, json={"days": 5}).json()
    assert f["status"] == "frozen" and f["freeze_days_used"] == 5
    assert f["end_date"] == str(gym_today() + timedelta(days=29 + 5))
    r = client.post("/api/checkins", headers=owner, json={"member_id": mid})
    assert r.status_code == 409 and "frozen" in r.json()["detail"]

    u = client.post(f"/api/memberships/{ms['id']}/unfreeze", headers=owner).json()
    assert u["status"] == "active" and u["freeze_days_used"] == 0
    assert u["end_date"] == str(gym_today() + timedelta(days=29))
    assert client.post("/api/checkins", headers=owner, json={"member_id": mid}).status_code == 201


def test_front_desk_cannot_freeze_or_cancel(client, desk, owner):
    mid = new_member(client, desk)["member"]["id"]
    ms = activate(client, desk, mid)["membership"]
    assert client.post(f"/api/memberships/{ms['id']}/freeze", headers=desk,
                       json={"days": 1}).status_code == 403
    assert client.post(f"/api/memberships/{ms['id']}/cancel", headers=desk,
                       json={"reason": "moving"}).status_code == 403
    c = client.post(f"/api/memberships/{ms['id']}/cancel", headers=owner, json={"reason": "moving"})
    assert c.json()["status"] == "cancelled"
    assert client.post("/api/checkins", headers=owner, json={"member_id": mid}).status_code == 409


# ---------------------------------------------------------------- refunds & invoices
def test_refund_owner_only_and_reduces_paid(client, owner):
    manager = auth(client, "manager")
    mid = new_member(client, owner)["member"]["id"]
    out = activate(client, owner, mid)
    pid = out["payment"]["id"]
    assert client.post(f"/api/payments/{pid}/refund", headers=manager,
                       json={"reason": "duplicate"}).status_code == 403
    r = client.post(f"/api/payments/{pid}/refund", headers=owner, json={"reason": "duplicate"})
    assert r.status_code == 200 and r.json()["status"] == "refunded"
    ms = client.get(f"/api/members/{mid}/memberships", headers=owner).json()[0]
    assert ms["paid_paise"] == 0
    assert client.post(f"/api/payments/{pid}/refund", headers=owner,
                       json={"reason": "again"}).status_code == 409


def test_gst_math_and_amount_in_words():
    t = gst_split(118000, 1800)
    assert t == {"taxable": 100000, "cgst": 9000, "sgst": 9000, "gst": 18000}
    assert words_inr(12345678) == "Rupees One Lakh Twenty Three Thousand Four Hundred Fifty Six and Seventy Eight Paise Only"
    assert words_inr(150000) == "Rupees One Thousand Five Hundred Only"


def test_invoice_staff_and_own_member_only(client, desk, owner):
    client.put("/api/gym", headers=owner, json={"gstin": "09ABCDE1234F1Z5"})
    a = new_member(client, desk, phone="9000011111")
    pid = activate(client, desk, a["member"]["id"])["payment"]["id"]
    html = client.get(f"/api/payments/{pid}/invoice", headers=desk).text
    assert "Tax Invoice" in html and "CGST @ 9%" in html and "GSTIN: 09ABCDE1234F1Z5" in html

    ha = first_login(client, "9000011111", a["temp_password"])
    assert client.get(f"/api/payments/{pid}/invoice", headers=ha).status_code == 200
    assert len(client.get("/api/me/payments", headers=ha).json()) == 1
    b = new_member(client, desk, phone="9000022222")
    hb = first_login(client, "9000022222", b["temp_password"])
    assert client.get(f"/api/payments/{pid}/invoice", headers=hb).status_code == 404


# ---------------------------------------------------------------- Razorpay
@pytest.fixture
def online(client, owner, monkeypatch):
    r = client.put("/api/gym", headers=owner, json={
        "razorpay_key_id": KEY_ID, "razorpay_key_secret": KEY_SECRET,
        "razorpay_webhook_secret": HOOK_SECRET})
    assert r.status_code == 200
    body = r.json()
    assert body["razorpay_configured"] and "razorpay_key_secret" not in body
    calls = []

    def fake_create_order(keys, amount, receipt, notes):
        assert keys.key_secret == KEY_SECRET  # decrypted correctly
        calls.append(amount)
        return {"id": f"order_{len(calls)}", "amount": amount}

    monkeypatch.setattr(rzp, "create_order", fake_create_order)
    return calls


def sign(order_id, payment_id, secret=KEY_SECRET):
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def test_member_pays_online_from_app(client, desk, online):
    created = new_member(client, desk, phone="9555000111")
    ms = sell(client, desk, created["member"]["id"])
    h = first_login(client, "9555000111", created["temp_password"])

    o = client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=h)
    assert o.status_code == 200, o.text
    o = o.json()
    assert o["amount_paise"] == ms["amount_due_paise"] and o["key_id"] == KEY_ID
    # same order reused if they tap pay again
    assert client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=h).json()["order_id"] == o["order_id"]
    assert online == [ms["amount_due_paise"]]

    bad = client.post("/api/payments/razorpay/verify", headers=h, json={
        "razorpay_order_id": o["order_id"], "razorpay_payment_id": "pay_1",
        "razorpay_signature": "0" * 64})
    assert bad.status_code == 400
    ok = client.post("/api/payments/razorpay/verify", headers=h, json={
        "razorpay_order_id": o["order_id"], "razorpay_payment_id": "pay_1",
        "razorpay_signature": sign(o["order_id"], "pay_1")})
    assert ok.status_code == 200 and ok.json()["status"] == "paid" and ok.json()["invoice_no"]
    me = client.get("/api/members/me", headers=h).json()
    assert me["current_membership"]["status"] == "active"


def test_member_cannot_pay_for_someone_else(client, desk, online):
    a = new_member(client, desk, phone="9555000222")
    b = new_member(client, desk, phone="9555000333")
    ms_b = sell(client, desk, b["member"]["id"])
    ha = first_login(client, "9555000222", a["temp_password"])
    assert client.post(f"/api/memberships/{ms_b['id']}/razorpay-order", headers=ha).status_code == 404


def test_webhook_signature_and_idempotency(client, desk, online):
    mid = new_member(client, desk)["member"]["id"]
    ms = sell(client, desk, mid)
    o = client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=desk).json()
    event = {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_W1", "order_id": o["order_id"], "amount": o["amount_paise"]}}}}
    body = json.dumps(event).encode()
    good_sig = hmac.new(HOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()

    assert client.post("/api/webhooks/razorpay/demo", content=body,
                       headers={"X-Razorpay-Signature": "bad"}).status_code == 401
    for _ in range(2):  # Razorpay retries webhooks; second delivery must be a no-op
        r = client.post("/api/webhooks/razorpay/demo", content=body,
                        headers={"X-Razorpay-Signature": good_sig})
        assert r.status_code == 200 and r.json()["result"] == "paid"
    pays = client.get(f"/api/payments?member_id={mid}", headers=auth(client, "owner")).json()
    assert len(pays) == 1 and pays[0]["status"] == "paid"
    ms_now = client.get(f"/api/members/{mid}/memberships", headers=desk).json()[0]
    assert ms_now["paid_paise"] == ms["amount_due_paise"]


def test_webhook_amount_mismatch_not_settled(client, desk, online):
    ms = sell(client, desk, new_member(client, desk)["member"]["id"])
    o = client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=desk).json()
    body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_X", "order_id": o["order_id"], "amount": 1}}}}).encode()
    sig = hmac.new(HOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    r = client.post("/api/webhooks/razorpay/demo", content=body, headers={"X-Razorpay-Signature": sig})
    assert r.json()["result"] == "amount_mismatch"


def test_online_payment_without_keys_is_400(client, desk):
    ms = sell(client, desk, new_member(client, desk)["member"]["id"])
    r = client.post(f"/api/memberships/{ms['id']}/razorpay-order", headers=desk)
    assert r.status_code == 400


# ---------------------------------------------------------------- payment links
def test_pay_link_page_and_payment(client, desk, online):
    mid = new_member(client, desk)["member"]["id"]
    ms = sell(client, desk, mid)
    link = client.post(f"/api/memberships/{ms['id']}/pay-link", headers=desk).json()
    assert link["url"].startswith("https://api.liftline.test/pay/")
    token = link["url"].rsplit("/", 1)[1]

    page = client.get(f"/pay/{token}")
    assert page.status_code == 200 and "₹2,000" in page.text and "Ravi Kumar" in page.text
    assert page.headers["cache-control"] == "no-store"

    o = client.post(f"/api/pay/{token}/order").json()
    v = client.post(f"/api/pay/{token}/verify", json={
        "razorpay_order_id": o["order_id"], "razorpay_payment_id": "pay_L",
        "razorpay_signature": sign(o["order_id"], "pay_L")})
    assert v.status_code == 200 and v.json()["status"] == "paid"
    assert "fully paid" in client.get(f"/pay/{token}").text


def test_renew_link_creates_membership_on_first_use(client, desk, online):
    mid = new_member(client, desk)["member"]["id"]
    activate(client, desk, mid)
    plan = plan_id(client, desk, "Monthly")
    token = client.post(f"/api/members/{mid}/renew-link?plan_id={plan}",
                        headers=desk).json()["url"].rsplit("/", 1)[1]
    page = client.get(f"/pay/{token}")
    assert "₹1,500" in page.text  # renewal: no joining fee
    o1 = client.post(f"/api/pay/{token}/order").json()
    o2 = client.post(f"/api/pay/{token}/order").json()
    assert o1["order_id"] == o2["order_id"]  # no duplicate membership or order
    history = client.get(f"/api/members/{mid}/memberships", headers=desk).json()
    assert [m["status"] for m in history] == ["pending_payment", "active"]


def test_link_tokens_and_login_tokens_do_not_mix(client, desk, online):
    ms = sell(client, desk, new_member(client, desk)["member"]["id"])
    token = client.post(f"/api/memberships/{ms['id']}/pay-link", headers=desk).json()["url"].rsplit("/", 1)[1]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    login_token = desk["Authorization"].split()[1]
    assert client.get(f"/pay/{login_token}").status_code == 404
    assert client.post(f"/api/pay/{login_token}/order").status_code == 404
    assert client.get("/pay/garbage").status_code == 404


# ---------------------------------------------------------------- settings
def test_settings_validation_and_permissions(client, owner, desk):
    assert client.put("/api/gym", headers=owner, json={"settings": {"hack": 1}}).status_code == 422
    assert client.put("/api/gym", headers=owner, json={"timezone": "Mars/Base"}).status_code == 400
    assert client.put("/api/gym", headers=owner, json={"gstin": "short"}).status_code == 422
    assert client.put("/api/gym", headers=desk, json={"name": "X"}).status_code == 403
    g = client.get("/api/gym", headers=desk).json()
    assert g["code"] == "demo" and g["razorpay_key_id"] is None


def test_member_self_service_links_offline_then_online(client, desk, owner, monkeypatch):
    a = new_member(client, desk, phone="9666000111")
    ms = sell(client, desk, a["member"]["id"])
    h = first_login(client, "9666000111", a["temp_password"])
    # no Razorpay yet: apps are told, and member links are refused with a clear message
    assert client.get("/api/gym", headers=h).json()["online_payments"] is False
    r = client.post(f"/api/me/memberships/{ms['id']}/pay-link", headers=h)
    assert r.status_code == 400 and "desk" in r.json()["detail"]
    client.put("/api/gym", headers=owner, json={"razorpay_key_id": KEY_ID, "razorpay_key_secret": KEY_SECRET})
    assert client.get("/api/gym", headers=h).json()["online_payments"] is True
    link = client.post(f"/api/me/memberships/{ms['id']}/pay-link", headers=h)
    assert link.status_code == 200 and "/pay/" in link.json()["url"]
    renew = client.post(f"/api/me/renew-link?plan_id={plan_id(client, h, 'Quarterly')}", headers=h)
    assert renew.status_code == 200
    b = new_member(client, desk, phone="9666000222")
    hb = first_login(client, "9666000222", b["temp_password"])
    assert client.post(f"/api/me/memberships/{ms['id']}/pay-link", headers=hb).status_code == 404
