"""Owner removes a staff member's access when they leave; it bites immediately and is logged."""
from conftest import DEMO_PW, auth, login


def _staff(client, owner, login_id):
    return next(s for s in client.get("/api/staff", headers=owner).json() if s["login_id"] == login_id)


def test_owner_removes_and_restores_staff_access(client):
    owner = auth(client, "owner")
    desk = auth(client, "desk")
    sid = _staff(client, owner, "desk")["id"]
    r = client.put(f"/api/staff/{sid}/active", headers=owner, json={"active": False})
    assert r.status_code == 200 and r.json()["active"] is False
    assert client.get("/api/auth/me", headers=desk).status_code == 401  # existing session stops working
    assert login(client, "desk", DEMO_PW).status_code == 401  # and can't sign in again
    assert any(a["action"] == "staff.deactivate" for a in client.get("/api/audit", headers=owner).json())
    assert client.put(f"/api/staff/{sid}/active", headers=owner, json={"active": True}).status_code == 200
    assert login(client, "desk", DEMO_PW).status_code == 200


def test_guards(client):
    owner = auth(client, "owner")
    me = _staff(client, owner, "owner")["id"]
    assert client.put(f"/api/staff/{me}/active", headers=owner, json={"active": False}).status_code == 400
    sid = _staff(client, owner, "desk")["id"]
    for who in ("manager", "desk", "trainer"):  # only staff:manage
        assert client.put(f"/api/staff/{sid}/active", headers=auth(client, who), json={"active": False}).status_code == 403
    member_user = login(client, "9990000001", DEMO_PW).json()
    mid = client.get("/api/auth/me", headers={"Authorization": f"Bearer {member_user['access_token']}"}).json()["id"]
    assert client.put(f"/api/staff/{mid}/active", headers=owner, json={"active": False}).status_code == 404
    assert client.put("/api/staff/999999/active", headers=owner, json={"active": False}).status_code == 404
