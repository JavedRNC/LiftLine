"""Forgotten passwords: owner resets staff and members, the platform admin resets owners."""
from conftest import DEMO_PW, auth, first_login, login, new_member


def _staff_id(client, owner, login_id):
    return next(s["id"] for s in client.get("/api/staff", headers=owner).json() if s["login_id"] == login_id)


def test_owner_resets_staff_password(client):
    owner = auth(client, "owner")
    desk = auth(client, "desk")
    r = client.post(f"/api/staff/{_staff_id(client, owner, 'desk')}/reset-password", headers=owner)
    assert r.status_code == 200, r.text
    temp = r.json()["temp_password"]
    assert r.json()["login_id"] == "desk" and len(temp) >= 8
    assert client.get("/api/auth/me", headers=desk).status_code == 401  # old sessions end
    assert login(client, "desk", DEMO_PW).status_code == 401  # old password gone
    h = first_login(client, "desk", temp, new="BrandNew12345")  # must set their own
    assert client.get("/api/auth/me", headers=h).json()["must_change_password"] is False
    assert any(a["action"] == "password.reset" for a in client.get("/api/audit", headers=owner).json())


def test_owner_resets_member_password(client):
    owner = auth(client, "owner")
    m = new_member(client, owner, phone="9876500011")
    first_login(client, "9876500011", m["temp_password"], new="Mine12345")
    r = client.post(f"/api/members/{m['member']['id']}/reset-password", headers=owner)
    assert r.status_code == 200
    tok = login(client, "9876500011", r.json()["temp_password"]).json()
    assert tok["must_change_password"] is True


def test_reset_rules(client):
    owner = auth(client, "owner")
    me = _staff_id(client, owner, "owner")
    assert client.post(f"/api/staff/{me}/reset-password", headers=owner).status_code == 400
    sid = _staff_id(client, owner, "trainer")
    for who in ("manager", "desk", "trainer", "9990000001"):
        assert client.post(f"/api/staff/{sid}/reset-password", headers=auth(client, who)).status_code == 403
    assert client.post("/api/staff/999999/reset-password", headers=owner).status_code == 404
    assert client.post("/api/members/999999/reset-password", headers=owner).status_code == 404


def test_admin_resets_owner_and_owner_cannot_reset_owner(client, root):
    gyms = client.get("/api/admin/gyms", headers=root).json()
    demo = next(g for g in gyms if g["code"] == "demo")
    r = client.post(f"/api/admin/gyms/{demo['id']}/reset-owner-password", headers=root)
    assert r.status_code == 200 and r.json()["login_id"] == "owner"
    assert login(client, "owner", DEMO_PW).status_code == 401
    h = first_login(client, "owner", r.json()["temp_password"], new="OwnerNew12345")
    assert client.get("/api/dashboard", headers=h).status_code == 200
    # gym staff can't use the admin route
    assert client.post(f"/api/admin/gyms/{demo['id']}/reset-owner-password", headers=h).status_code == 403
    assert client.post("/api/admin/gyms/999999/reset-owner-password", headers=root).status_code == 404
