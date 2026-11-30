"""Tenant isolation: gym B can never see or touch gym A's data."""
import pytest

from conftest import activate, auth, new_member, plan_id


@pytest.fixture
def gym_b(client, root) -> dict:
    r = client.post("/api/admin/gyms", headers=root, json={
        "code": "gym-b", "name": "Gym B", "owner_login_id": "owner", "owner_name": "B Owner"})
    assert r.status_code == 201, r.text
    temp = r.json()["owner_temp_password"]
    h = auth(client, "owner", temp, gym_code="gym-b")
    r = client.post("/api/auth/password", headers=h,
                    json={"current_password": temp, "new_password": "GymBOwner123"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    client.post("/api/plans", headers=h,
                json={"name": "Monthly", "duration_days": 30, "price_paise": 100000})
    return h


def test_cross_tenant_reads_are_404(client, owner, gym_b):
    a_member = new_member(client, owner)["member"]
    assert client.get(f"/api/members/{a_member['id']}", headers=gym_b).status_code == 404
    assert client.put(f"/api/members/{a_member['id']}", headers=gym_b,
                      json={"name": "Hacked"}).status_code == 404
    assert client.delete(f"/api/members/{a_member['id']}", headers=gym_b).status_code == 404
    assert client.get(f"/api/members/{a_member['id']}/memberships",
                      headers=gym_b).status_code == 404
    assert client.get("/api/members", headers=gym_b).json()["total"] == 0


def test_cross_tenant_writes_are_404(client, owner, gym_b):
    a_member = new_member(client, owner)["member"]
    a_plan = plan_id(client, owner)
    b_plan = plan_id(client, gym_b)
    # B's plan + A's member, and A's plan + B's member: both refused
    assert client.post("/api/memberships", headers=gym_b,
                       json={"member_id": a_member["id"], "plan_id": b_plan}).status_code == 404
    b_member = new_member(client, gym_b, phone="9111111111")["member"]
    assert client.post("/api/memberships", headers=gym_b,
                       json={"member_id": b_member["id"], "plan_id": a_plan}).status_code == 404
    assert client.post("/api/checkins", headers=gym_b,
                       json={"member_id": a_member["id"]}).status_code == 404
    a_ms = activate(client, owner, a_member["id"])["membership"]
    assert client.post("/api/payments", headers=gym_b,
                       json={"membership_id": a_ms["id"], "method": "cash",
                             "amount_paise": 1}).status_code == 404


def test_gym_id_in_body_is_ignored(client, owner, gym_b):
    r = client.post("/api/members", headers=gym_b,
                    json={"name": "Sneaky", "phone": "9222222222", "gym_id": 1})
    assert r.status_code == 201
    names = [m["name"] for m in client.get("/api/members", headers=owner).json()["items"]]
    assert "Sneaky" not in names


def test_plans_and_dashboard_are_per_gym(client, owner, gym_b):
    activate(client, owner, new_member(client, owner)["member"]["id"])
    assert client.get("/api/dashboard", headers=owner).json()["active_members"] == 1
    assert client.get("/api/dashboard", headers=gym_b).json()["active_members"] == 0
    assert [p["name"] for p in client.get("/api/plans", headers=gym_b).json()] == ["Monthly"]


def test_same_phone_allowed_in_two_gyms(client, owner, gym_b):
    new_member(client, owner, phone="9333333333")
    new_member(client, gym_b, phone="9333333333")
