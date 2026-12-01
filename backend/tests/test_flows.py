"""End-to-end workflow: join -> pay -> check in -> dashboard, plus the business rules."""
import re

from sqlalchemy import select

from app import db as dbmod
from app.models import AuditLog
from conftest import activate, auth, new_member, plan_id


def test_join_pay_checkin_dashboard(client, desk, owner):
    created = new_member(client, desk)
    assert created["login_id"] == "9876500001" and created["temp_password"]
    mid = created["member"]["id"]

    out = activate(client, desk, mid)
    ms, pay = out["membership"], out["payment"]
    assert ms["status"] == "pending_payment"
    assert ms["amount_due_paise"] == 150000 + 50000  # first ever -> joining fee applies
    assert pay["status"] == "paid" and re.fullmatch(r"DEMO-\d{4}-00001", pay["invoice_no"])

    detail = client.get(f"/api/members/{mid}", headers=desk).json()
    assert detail["current_membership"]["status"] == "active"

    assert client.post("/api/checkins", headers=desk, json={"member_id": mid}).status_code == 201
    assert client.post("/api/checkins", headers=desk, json={"member_id": mid}).status_code == 409

    d = client.get("/api/dashboard", headers=owner).json()
    assert d["active_members"] == 1 and d["todays_checkins"] == 1
    assert d["revenue_today_paise"] == 200000 and d["revenue_month_paise"] == 200000
    assert d["new_members_month"] >= 1


def test_renewal_starts_after_current_and_skips_joining_fee(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    first = activate(client, desk, mid)["membership"]
    second = client.post("/api/memberships", headers=desk,
                         json={"member_id": mid, "plan_id": plan_id(client, desk)}).json()
    assert second["start_date"] > first["end_date"]
    assert second["amount_due_paise"] == 150000


def test_overlapping_and_double_pending_rejected(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    ms = activate(client, desk, mid)["membership"]
    r = client.post("/api/memberships", headers=desk, json={
        "member_id": mid, "plan_id": plan_id(client, desk), "start_date": ms["start_date"]})
    assert r.status_code == 409
    client.post("/api/memberships", headers=desk,
                json={"member_id": mid, "plan_id": plan_id(client, desk)})
    r = client.post("/api/memberships", headers=desk,
                    json={"member_id": mid, "plan_id": plan_id(client, desk, "Annual")})
    assert r.status_code == 409


def test_checkin_requires_paid_membership(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    assert client.post("/api/checkins", headers=desk, json={"member_id": mid}).status_code == 409
    client.post("/api/memberships", headers=desk,
                json={"member_id": mid, "plan_id": plan_id(client, desk)})
    assert client.post("/api/checkins", headers=desk, json={"member_id": mid}).status_code == 409


def test_overpayment_rejected_and_fully_paid_cannot_pay_again(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    ms = client.post("/api/memberships", headers=desk,
                     json={"member_id": mid, "plan_id": plan_id(client, desk)}).json()
    over = client.post("/api/payments", headers=desk, json={
        "membership_id": ms["id"], "method": "upi", "amount_paise": ms["amount_due_paise"] + 1})
    assert over.status_code == 400
    ok = client.post("/api/payments", headers=desk, json={
        "membership_id": ms["id"], "method": "upi", "amount_paise": ms["amount_due_paise"]})
    assert ok.status_code == 201
    again = client.post("/api/payments", headers=desk, json={
        "membership_id": ms["id"], "method": "upi", "amount_paise": 100})
    assert again.status_code == 409


def test_duplicate_phone_rejected(client, desk):
    new_member(client, desk, phone="9555555555")
    r = client.post("/api/members", headers=desk, json={"name": "Dup", "phone": "9555555555"})
    assert r.status_code == 409


def test_soft_delete_keeps_history_and_disables_login(client, owner):
    created = new_member(client, owner, phone="9666666666")
    mid = created["member"]["id"]
    activate(client, owner, mid)
    assert client.delete(f"/api/members/{mid}", headers=owner).status_code == 204
    assert client.get("/api/members?q=9666666666", headers=owner).json()["total"] == 0
    listed = client.get("/api/members?q=9666666666&include_inactive=true", headers=owner).json()
    assert listed["items"][0]["active"] is False
    assert len(client.get(f"/api/payments?member_id={mid}", headers=owner).json()) == 1
    r = client.post("/api/auth/login", json={"gym_code": "demo", "login_id": "9666666666",
                                              "password": created["temp_password"]})
    assert r.status_code == 401


def test_member_search_and_pagination(client, desk):
    base = client.get("/api/members", headers=desk).json()["total"]  # seeded demo member
    for i in range(30):
        new_member(client, desk, phone=f"98000000{i:02d}", name=f"Person {i:02d}",
                   create_login=False)
    page = client.get("/api/members?page=2&page_size=25", headers=desk).json()
    assert page["total"] == base + 30 and len(page["items"]) == base + 5
    found = client.get("/api/members?q=Person 07", headers=desk).json()
    assert [m["name"] for m in found["items"]] == ["Person 07"]
    # SQL metacharacters are just data
    assert client.get("/api/members?q=' OR 1=1 --", headers=desk).json()["total"] == 0


def test_member_sees_own_profile_and_checkins(client, desk):
    created = new_member(client, desk, phone="9777777777")
    activate(client, desk, created["member"]["id"])
    client.post("/api/checkins", headers=desk, json={"member_id": created["member"]["id"]})
    h = auth(client, "9777777777", created["temp_password"])
    r = client.post("/api/auth/password", headers=h, json={
        "current_password": created["temp_password"], "new_password": "Member12345"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    me = client.get("/api/members/me", headers=h).json()
    assert me["phone"] == "9777777777" and me["current_membership"]["status"] == "active"
    assert len(client.get("/api/me/checkins", headers=h).json()) == 1


def test_money_and_member_changes_are_audited(client, desk):
    mid = new_member(client, desk)["member"]["id"]
    activate(client, desk, mid)
    with dbmod.SessionLocal() as s:
        actions = set(s.scalars(select(AuditLog.action)).all())
    assert {"member.create", "membership.sell", "payment.take"} <= actions


def test_seed_is_idempotent(client):
    from app.config import get_settings
    from app.models import MembershipPlan, SaaSPlan, User
    from app.seed import seed_platform
    with dbmod.SessionLocal() as s:
        before = [s.query(m).count() for m in (SaaSPlan, MembershipPlan, User)]
        seed_platform(s, get_settings())
        seed_platform(s, get_settings())
        after = [s.query(m).count() for m in (SaaSPlan, MembershipPlan, User)]
    assert before == after
