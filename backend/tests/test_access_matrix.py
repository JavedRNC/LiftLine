"""Access matrix: each role can call exactly the endpoints it should.

Allowed means "not 401/403" (the call may still 404/409 on business rules).
"""
import pytest

from conftest import ROOT_PW, auth

ROLES = ["owner", "manager", "front_desk", "trainer", "member", "super_admin"]

# endpoint -> roles allowed
MATRIX = {
    ("GET", "/api/members"): {"owner", "manager", "front_desk", "trainer"},
    ("POST", "/api/members"): {"owner", "manager", "front_desk"},
    ("DELETE", "/api/members/999"): {"owner", "manager"},
    ("GET", "/api/members/me"): {"owner", "manager", "front_desk", "trainer", "member"},
    ("GET", "/api/plans"): {"owner", "manager", "front_desk", "trainer", "member"},
    ("POST", "/api/plans"): {"owner", "manager"},
    ("POST", "/api/memberships"): {"owner", "manager", "front_desk"},
    ("POST", "/api/payments"): {"owner", "manager", "front_desk"},
    ("GET", "/api/payments"): {"owner", "manager"},
    ("POST", "/api/checkins"): {"owner", "manager", "front_desk"},
    ("GET", "/api/checkins/today"): {"owner", "manager", "front_desk", "trainer"},
    ("GET", "/api/dashboard"): {"owner", "manager"},
    ("GET", "/api/staff"): {"owner", "manager"},
    ("POST", "/api/staff"): {"owner"},
    ("GET", "/api/dues"): {"owner", "manager", "front_desk"},
    ("POST", "/api/payments/999/refund"): {"owner"},
    ("POST", "/api/memberships/999/freeze"): {"owner", "manager"},
    ("PUT", "/api/gym"): {"owner"},
    ("GET", "/api/gym"): {"owner", "manager", "front_desk", "trainer", "member"},
    ("GET", "/api/members/import/template"): {"owner", "manager"},
    ("GET", "/api/reminders/pending"): {"owner", "manager", "front_desk"},
    ("POST", "/api/classes"): {"owner", "manager"},
    ("GET", "/api/classes"): {"owner", "manager", "front_desk", "trainer", "member"},
    ("GET", "/api/leads"): {"owner", "manager", "front_desk"},
    ("GET", "/api/audit"): {"owner"},
    ("GET", "/api/payroll?month=2026-01"): {"owner"},
    ("GET", "/api/reports/members.xlsx"): {"owner", "manager"},
    ("POST", "/api/staff/attendance/mark"): {"owner", "manager"},
    ("GET", "/api/admin/gyms"): {"super_admin"},
    ("POST", "/api/admin/gyms"): {"super_admin"},
}

BODIES = {
    ("POST", "/api/members"): {"name": "Matrix", "phone": "9444444444", "create_login": False},
    ("POST", "/api/plans"): {"name": "Test", "duration_days": 7, "price_paise": 100},
    ("POST", "/api/memberships"): {"member_id": 999, "plan_id": 999},
    ("POST", "/api/payments"): {"membership_id": 999, "method": "cash", "amount_paise": 100},
    ("POST", "/api/checkins"): {"member_id": 999},
    ("POST", "/api/staff"): {"login_id": "newstaff", "name": "N", "role": "trainer"},
    ("POST", "/api/payments/999/refund"): {"reason": "test"},
    ("POST", "/api/memberships/999/freeze"): {"days": 1},
    ("PUT", "/api/gym"): {"name": "Demo Fitness Club"},
    ("POST", "/api/classes"): {"title": "T", "starts_at": "2030-01-01T07:00:00+05:30",
                               "ends_at": "2030-01-01T08:00:00+05:30", "capacity": 5},
    ("POST", "/api/staff/attendance/mark"): {"user_id": 999, "day": "2026-01-01", "status": "present"},
    ("POST", "/api/admin/gyms"): {"code": "mx", "name": "MX", "owner_login_id": "o1",
                                  "owner_name": "O"},
}

LOGINS = {"owner": "owner", "manager": "manager", "front_desk": "desk",
          "trainer": "trainer", "member": "9990000001"}


@pytest.fixture
def headers_for(client):
    cache = {}

    def get(role):
        if role not in cache:
            if role == "super_admin":
                h = auth(client, "root", ROOT_PW, gym_code=None)
                r = client.post("/api/auth/password", headers=h, json={
                    "current_password": ROOT_PW, "new_password": "RootChanged123!"})
                cache[role] = {"Authorization": f"Bearer {r.json()['access_token']}"}
            else:
                cache[role] = auth(client, LOGINS[role])
        return cache[role]

    return get


@pytest.mark.parametrize("endpoint", list(MATRIX), ids=lambda e: f"{e[0]} {e[1]}")
@pytest.mark.parametrize("role", ROLES)
def test_access_matrix(client, headers_for, role, endpoint):
    method, path = endpoint
    r = client.request(method, path, headers=headers_for(role), json=BODIES.get(endpoint))
    allowed = role in MATRIX[endpoint]
    if allowed:
        assert r.status_code not in (401, 403), f"{role} should reach {method} {path}: {r.text}"
    else:
        assert r.status_code == 403, f"{role} must be denied {method} {path}: {r.status_code}"


def test_extra_permission_grant_works_and_unknown_is_rejected(client, owner):
    r = client.post("/api/staff", headers=owner, json={
        "login_id": "tr2", "name": "T2", "role": "trainer", "permissions": ["dashboard:view"]})
    assert r.status_code == 201
    temp = r.json()["temp_password"]
    h = auth(client, "tr2", temp)
    r = client.post("/api/auth/password", headers=h,
                    json={"current_password": temp, "new_password": "TrainerTwo123"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/dashboard", headers=h).status_code == 200
    assert client.post("/api/staff", headers=owner, json={
        "login_id": "tr3", "name": "T3", "role": "trainer",
        "permissions": ["platform:manage"]}).status_code == 400


def test_staff_cannot_create_owner_or_super_admin(client, owner):
    for role in ("owner", "super_admin", "member"):
        r = client.post("/api/staff", headers=owner,
                        json={"login_id": f"x{role}", "name": "X", "role": role})
        assert r.status_code == 422
