"""Phase 4/5: leads, staff attendance & payroll, audit, reports, media signing."""
import hashlib
import io
from datetime import date

from openpyxl import load_workbook

from app.routers.ops import compute_payroll, working_days
from conftest import activate, auth, gym_today, new_member


# ---------------------------------------------------------------- leads
def test_lead_lifecycle_and_conversion(client, desk):
    r = client.post("/api/leads", headers=desk, json={
        "name": "Walk In", "phone": "9600000001", "source": "walk-in", "interest": "weight loss",
        "follow_up_on": str(gym_today())})
    assert r.status_code == 201
    lead = r.json()
    assert [l["id"] for l in client.get("/api/leads/follow-ups", headers=desk).json()] == [lead["id"]]
    client.put(f"/api/leads/{lead['id']}", headers=desk, json={"status": "trial", "notes": "3-day trial"})
    assert client.put(f"/api/leads/{lead['id']}", headers=desk,
                      json={"status": "converted"}).status_code == 400

    conv = client.post(f"/api/leads/{lead['id']}/convert", headers=desk)
    assert conv.status_code == 201 and conv.json()["temp_password"]
    assert client.post(f"/api/leads/{lead['id']}/convert", headers=desk).status_code == 409
    after = client.get("/api/leads?status=converted", headers=desk).json()
    assert after[0]["member_id"] == conv.json()["member"]["id"]
    assert client.get("/api/leads", headers=auth(client, "trainer")).status_code == 403


# ---------------------------------------------------------------- staff attendance & payroll
def test_payroll_math():
    days = working_days("2026-02", weekly_off=[6])  # Feb 2026 minus Sundays
    assert len(days) == 24
    recs = {d: "present" for d in days[:20]}
    recs[days[20]] = "half"
    recs[days[21]] = "leave"
    recs[days[22]] = "leave"
    recs[days[23]] = "leave"
    out = compute_payroll(2_400_000, 2, days, recs)
    # payable = 20 + 0.5 + min(3, 2) = 22.5 of 24 -> 1.5 days deducted at 1,00,000/day
    assert out["present_days"] == 20.5 and out["leave_days"] == 3
    assert out["deductions_paise"] == 150_000


def test_staff_self_attendance_and_payroll_flow(client, owner, desk):
    staff = {s["login_id"]: s["id"] for s in client.get("/api/staff", headers=owner).json()}
    assert client.post("/api/staff/attendance/check-out", headers=desk).status_code == 409
    assert client.post("/api/staff/attendance/check-in", headers=desk).status_code == 200
    assert client.post("/api/staff/attendance/check-in", headers=desk).status_code == 409
    assert client.post("/api/staff/attendance/check-out", headers=desk).json()["check_out"]

    month = gym_today().strftime("%Y-%m")
    mine = client.get(f"/api/staff/attendance?month={month}", headers=desk).json()
    assert len(mine) == 1 and mine[0]["user_id"] == staff["desk"]
    # desk cannot see others even when asking
    assert all(r["user_id"] == staff["desk"] for r in client.get(
        f"/api/staff/attendance?month={month}&user_id={staff['trainer']}", headers=desk).json())

    member = new_member(client, owner, phone="9600000009")
    assert client.put(f"/api/staff/{member['member']['user_id']}/salary", headers=owner,
                      json={"monthly_paise": 100}).status_code == 400
    assert client.put(f"/api/staff/{staff['desk']}/salary", headers=desk,
                      json={"monthly_paise": 100}).status_code == 403
    assert client.put(f"/api/staff/{staff['desk']}/salary", headers=owner,
                      json={"monthly_paise": 1_500_000}).status_code == 200

    run = client.post("/api/payroll/run", headers=owner, json={"month": month})
    assert run.status_code == 200 and len(run.json()) == 1
    p = run.json()[0]
    assert p["user_id"] == staff["desk"] and p["present_days"] == 1
    adj = client.put(f"/api/payroll/{p['id']}", headers=owner, json={"bonus_paise": 50_000}).json()
    assert adj["net_paise"] == p["net_paise"] + 50_000
    assert client.post(f"/api/payroll/{p['id']}/pay", headers=owner).json()["status"] == "paid"
    assert client.put(f"/api/payroll/{p['id']}", headers=owner, json={"bonus_paise": 1}).status_code == 409
    rerun = client.post("/api/payroll/run", headers=owner, json={"month": month}).json()
    assert rerun[0]["status"] == "paid" and rerun[0]["net_paise"] == adj["net_paise"]  # untouched
    assert client.post("/api/payroll/run", headers=owner, json={"month": "2099-01"}).status_code == 400
    assert client.get(f"/api/payroll?month={month}", headers=auth(client, "manager")).status_code == 403


# ---------------------------------------------------------------- audit
def test_audit_view_owner_only_and_filters(client, owner, desk):
    activate(client, desk, new_member(client, desk)["member"]["id"])
    rows = client.get("/api/audit?action=payment", headers=owner).json()
    assert rows and all(r["action"].startswith("payment") for r in rows)
    assert rows[0]["actor_name"] == "Demo Front Desk"
    older = client.get(f"/api/audit?before_id={rows[0]['id']}", headers=owner).json()
    assert all(r["id"] < rows[0]["id"] for r in older)
    assert client.get("/api/audit", headers=auth(client, "manager")).status_code == 403


# ---------------------------------------------------------------- reports
def test_excel_reports(client, owner, desk):
    mid = new_member(client, desk, phone="9611111111", name="Report Person")["member"]["id"]
    activate(client, desk, mid)
    client.post("/api/checkins", headers=desk, json={"member_id": mid})
    client.post("/api/leads", headers=desk, json={"name": "L", "phone": "9622222222"})

    def rows(path):
        r = client.get(path, headers=owner)
        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith("application/vnd.openxmlformats")
        return list(load_workbook(io.BytesIO(r.content)).active.iter_rows(values_only=True))

    members = rows("/api/reports/members.xlsx")
    assert members[0][0] == "Name" and any(r[0] == "Report Person" and r[5] == "Monthly" for r in members)
    pays = rows("/api/reports/payments.xlsx")
    assert any(r[2] == "Report Person" and r[5] == 2000 for r in pays[1:])
    assert len(rows("/api/reports/checkins.xlsx")) == 2
    assert rows("/api/reports/leads.xlsx")[1][0] == "L"
    assert rows("/api/reports/dues.xlsx") == [("Member", "Phone", "Plan", "Start", "End", "Due (₹)",
                                              "Paid (₹)", "Balance (₹)")]
    assert client.get("/api/reports/members.xlsx", headers=desk).status_code == 403
    assert client.get("/api/reports/payments.xlsx?from=2026-05-01&to=2026-01-01",
                      headers=owner).status_code == 400


# ---------------------------------------------------------------- media
def test_media_signing_and_photo_url_validation(client, owner, desk, monkeypatch):
    from app.config import get_settings
    assert client.post("/api/media/sign", headers=owner,
                       json={"kind": "gym_logo"}).status_code == 400  # not configured
    monkeypatch.setattr(get_settings(), "cloudinary_url", "cloudinary://KEY123:SECRET456@democloud")
    mid = new_member(client, desk)["member"]["id"]
    r = client.post("/api/media/sign", headers=desk, json={"kind": "member_photo", "member_id": mid}).json()
    assert r["upload_url"] == "https://api.cloudinary.com/v1_1/democloud/image/upload"
    expected = hashlib.sha1(
        f"folder={r['folder']}&public_id={r['public_id']}&timestamp={r['timestamp']}SECRET456".encode()).hexdigest()
    assert r["signature"] == expected and r["api_key"] == "KEY123"
    assert client.post("/api/media/sign", headers=desk, json={"kind": "gym_logo"}).status_code == 403

    good = f"https://res.cloudinary.com/democloud/image/upload/v1/{r['folder']}/{r['public_id']}.jpg"
    assert client.put(f"/api/members/{mid}", headers=desk, json={"photo_url": good}).status_code == 200
    for bad in ("https://evil.example/x.jpg", "http://res.cloudinary.com/x/liftline/gym-1/a.jpg",
                "https://res.cloudinary.com/democloud/image/upload/liftline/gym-999/a.jpg"):
        assert client.put(f"/api/members/{mid}", headers=desk, json={"photo_url": bad}).status_code == 400
