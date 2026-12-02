"""Excel import + reminders + the daily job."""
import io
from datetime import timedelta
from urllib.parse import unquote

from openpyxl import Workbook, load_workbook

from conftest import auth, first_login, gym_today, new_member, plan_id

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def sheet(rows, header=("name", "phone", "plan", "start_date", "paid_amount", "gender")) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(list(header))
    for r in rows:
        ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(client, h, data, dry=False):
    return client.post(f"/api/members/import{'?dry_run=true' if dry else ''}", headers=h,
                       files={"file": ("m.xlsx", data, XLSX)})


# ---------------------------------------------------------------- import
def test_template_download(client, owner):
    r = client.get("/api/members/import/template", headers=owner)
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert [c.value for c in wb["members"][1]][:4] == ["name", "phone", "plan", "start_date"]
    assert "Monthly" in [r[0].value for r in wb["plans"].iter_rows()]


def test_dry_run_reports_every_error(client, owner):
    today = gym_today().strftime("%d-%m-%Y")
    data = sheet([
        ["Asha", "98765 43210", "Monthly", today, 1500, "female"],
        ["", "9876543211", "Monthly", today, "", ""],               # no name
        ["Bad Phone", "12345", "Monthly", today, "", ""],           # bad phone
        ["Dup", "+91 98765 43210", "Monthly", today, "", ""],       # dup within file
        ["Who", "9876543212", "Platinum", today, "", ""],           # unknown plan
        ["When", "9876543213", "Monthly", "31-31-2026", "", ""],    # bad date
        ["Rich", "9876543214", "Monthly", today, 999999, ""],       # paid > price
    ])
    r = upload(client, owner, data, dry=True).json()
    assert r["ok"] is False and r["rows"] == 7
    assert sorted(e["row"] for e in r["errors"]) == [3, 4, 5, 6, 7, 8]
    # a real import with errors is refused as a whole
    assert upload(client, owner, data).status_code == 400
    assert client.get("/api/members?q=Asha", headers=owner).json()["total"] == 0


def test_import_creates_members_memberships_and_logins(client, owner):
    start = gym_today() - timedelta(days=10)
    data = sheet([
        ["Asha Verma", "9876543210", "Monthly", start.strftime("%d/%m/%Y"), 1500, "female"],
        ["Vikram Singh", "+919876543219", "quarterly", start, 1000, "male"],
        ["Neha", "9876543218", "Monthly", start.strftime("%Y-%m-%d"), "", ""],
    ])
    assert upload(client, owner, data, dry=True).json() == {"ok": True, "rows": 3, "created": 0, "errors": []}
    r = upload(client, owner, data)
    assert r.status_code == 200 and r.headers["x-imported-count"] == "3"
    creds = list(load_workbook(io.BytesIO(r.content))["credentials"].iter_rows(values_only=True))
    assert creds[0][:5] == ("name", "phone", "gym_code", "login_id", "temp_password")
    by_phone = {row[1]: row for row in creds[1:]}
    assert set(by_phone) == {"9876543210", "9876543219", "9876543218"}

    asha = client.get("/api/members?q=Asha", headers=owner).json()["items"][0]
    ms = client.get(f"/api/members/{asha['id']}/memberships", headers=owner).json()[0]
    assert ms["status"] == "active" and ms["amount_due_paise"] == 150000  # no joining fee
    assert ms["end_date"] == str(start + timedelta(days=29))
    vikram = client.get("/api/members?q=Vikram", headers=owner).json()["items"][0]
    vms = client.get(f"/api/members/{vikram['id']}/memberships", headers=owner).json()[0]
    assert vms["status"] == "active" and vms["balance_paise"] == 400000 - 100000  # part paid
    neha = client.get("/api/members?q=Neha", headers=owner).json()["items"][0]
    assert client.get(f"/api/members/{neha['id']}/memberships", headers=owner).json()[0]["status"] == "pending_payment"

    # imported member logs in with the temp password and must change it
    h = first_login(client, "9876543210", by_phone["9876543210"][4])
    assert client.get("/api/members/me", headers=h).json()["name"] == "Asha Verma"

    # importing the same people again is refused
    assert upload(client, owner, data).status_code == 400


def test_import_permissions_and_bad_files(client, owner, desk):
    assert upload(client, desk, sheet([])).status_code == 403
    assert upload(client, owner, b"not an excel file").status_code == 400
    assert upload(client, owner, sheet([], header=("name", "phone"))).status_code == 400


# ---------------------------------------------------------------- reminders
def test_without_online_payments_reminders_say_pay_at_desk(client, desk):
    mid = new_member(client, desk, phone="9811100099", name="Dev Sen")["member"]["id"]
    ms = client.post("/api/memberships", headers=desk, json={
        "member_id": mid, "plan_id": plan_id(client, desk, "Day Pass"),
        "start_date": str(gym_today() + timedelta(days=3))}).json()
    client.post("/api/payments", headers=desk, json={
        "membership_id": ms["id"], "method": "cash", "amount_paise": ms["amount_due_paise"]})
    client.post("/api/reminders/run", headers=desk)
    p = [x for x in client.get("/api/reminders/pending", headers=desk).json() if x["member_id"] == mid][0]
    assert "front desk" in p["message"] and "/pay/" not in p["message"]
    assert p["whatsapp_url"].startswith("https://wa.me/919811100099")


def test_expiring_member_gets_one_reminder_with_renew_link(client, desk, owner):
    client.put("/api/gym", headers=owner, json={"razorpay_key_id": "rzp_test_x",
                                                "razorpay_key_secret": "secret_x"})
    mid = new_member(client, desk, phone="9811100000", name="Kiran Rao")["member"]["id"]
    # a Day Pass starting in 3 days ends in 3 days
    ms = client.post("/api/memberships", headers=desk, json={
        "member_id": mid, "plan_id": plan_id(client, desk, "Day Pass"),
        "start_date": str(gym_today() + timedelta(days=3))}).json()
    client.post("/api/payments", headers=desk, json={
        "membership_id": ms["id"], "method": "cash", "amount_paise": ms["amount_due_paise"]})

    r = client.post("/api/reminders/run", headers=desk).json()
    assert r["queued"] >= 1
    again = client.post("/api/reminders/run", headers=desk).json()
    assert again["queued"] == 0  # never twice on the same day

    pending = [p for p in client.get("/api/reminders/pending", headers=desk).json()
               if p["member_id"] == mid]
    assert len(pending) == 1
    p = pending[0]
    assert p["kind"] == "expiry_soon" and p["channel"] == "whatsapp_link"
    assert p["whatsapp_url"].startswith("https://wa.me/919811100000?text=")
    text = unquote(p["whatsapp_url"].split("text=")[1])
    assert "Hi Kiran" in text and "https://api.liftline.test/pay/" in text

    token = text.split("/pay/")[1].split()[0]
    assert client.get(f"/pay/{token}").status_code == 200

    sent = client.post(f"/api/reminders/{p['id']}/sent", headers=desk).json()
    assert sent["status"] == "sent"
    assert client.get("/api/dashboard", headers=owner).json()["pending_reminders"] == \
        len([x for x in client.get("/api/reminders/pending", headers=desk).json() if x["status"] == "queued"])


def test_renewed_member_is_not_reminded(client, desk):
    mid = new_member(client, desk, phone="9822200000")["member"]["id"]
    for start in (gym_today() + timedelta(days=3), gym_today() + timedelta(days=4)):
        ms = client.post("/api/memberships", headers=desk, json={
            "member_id": mid, "plan_id": plan_id(client, desk, "Day Pass"),
            "start_date": str(start)}).json()
        client.post("/api/payments", headers=desk, json={
            "membership_id": ms["id"], "method": "cash", "amount_paise": ms["amount_due_paise"]})
    client.post("/api/reminders/run", headers=desk)
    assert [p for p in client.get("/api/reminders/pending", headers=desk).json()
            if p["member_id"] == mid] == []


def test_custom_template_and_birthday(client, owner):
    client.put("/api/gym", headers=owner, json={"settings": {
        "templates": {"birthday": "Many happy returns {name} from {gym}!"}}})
    today = gym_today()
    new_member(client, owner, phone="9833300000", name="Meera Joshi",
               dob=str(today.replace(year=1995)), create_login=False)
    client.post("/api/reminders/run", headers=owner)
    msgs = [p["message"] for p in client.get("/api/reminders/pending", headers=owner).json()
            if p["kind"] == "birthday"]
    assert msgs == ["Many happy returns Meera from Demo Fitness Club!"]


def test_daily_job_needs_token_and_expires_memberships(client, desk):
    mid = new_member(client, desk, phone="9844400000")["member"]["id"]
    ms = client.post("/api/memberships", headers=desk, json={
        "member_id": mid, "plan_id": plan_id(client, desk, "Monthly"),
        "start_date": str(gym_today() - timedelta(days=30))}).json()  # ended yesterday
    client.post("/api/payments", headers=desk, json={
        "membership_id": ms["id"], "method": "cash", "amount_paise": ms["amount_due_paise"]})

    assert client.post("/api/jobs/daily").status_code == 401
    assert client.post("/api/jobs/daily", headers={"X-Cron-Token": "wrong"}).status_code == 401
    r = client.post("/api/jobs/daily", headers={"X-Cron-Token": "cron-test-token"})
    assert r.status_code == 200 and r.json()["expired"] >= 1 and r.json()["gyms"] >= 1

    hist = client.get(f"/api/members/{mid}/memberships", headers=desk).json()
    assert hist[0]["status"] == "expired"
    kinds = [p["kind"] for p in client.get("/api/reminders/pending", headers=desk).json()
             if p["member_id"] == mid]
    assert kinds == ["expired"]


def test_reminders_disabled_setting(client, owner):
    client.put("/api/gym", headers=owner, json={"settings": {"reminders_enabled": False}})
    new_member(client, owner, phone="9855500000", dob=str(gym_today().replace(year=1990)),
               create_login=False)
    assert client.post("/api/reminders/run", headers=owner).json()["queued"] == 0


def test_trainer_cannot_see_reminders(client):
    assert client.get("/api/reminders/pending", headers=auth(client, "trainer")).status_code == 403
