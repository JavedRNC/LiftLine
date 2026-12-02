"""UPI flow across both UIs: owner sets a UPI ID in the portal, a member pays from the app
("I've paid"), the desk confirms in the portal, and the member's balance clears."""
import json, os, random, sys, urllib.request
from playwright.sync_api import sync_playwright

PORTAL = os.environ.get("E2E_PORTAL", "http://localhost:3077")
APP = os.environ.get("E2E_APP", "http://localhost:3078")
API = os.environ.get("E2E_API", "http://localhost:8077")
errors = []


def api(method, path, body=None, token=None):
    req = urllib.request.Request(API + "/api" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


owner = api("POST", "/auth/login", {"gym_code": "demo", "login_id": "owner", "password": "DemoPass123!"})["access_token"]
phone = f"97{random.randint(10000000, 99999999)}"
m = api("POST", "/members", {"name": "Upi Tester", "phone": phone}, owner)
plans = api("GET", "/plans", token=owner)
api("POST", "/memberships", {"member_id": m["member"]["id"],
                             "plan_id": next(p["id"] for p in plans if p["name"] == "Monthly")}, owner)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
    portal = b.new_page(viewport={"width": 1280, "height": 900})
    portal.on("pageerror", lambda e: errors.append(f"portal: {e}"))
    portal.goto(PORTAL + "/login/")
    portal.get_by_label("Gym code", exact=True).fill("demo")
    portal.get_by_label("Login ID", exact=True).fill("owner")
    portal.get_by_label("Password", exact=True).fill("DemoPass123!")
    portal.get_by_role("button", name="Log in").click()
    portal.wait_for_url("**/dashboard/")
    portal.goto(PORTAL + "/settings/")
    portal.get_by_label("UPI ID for direct payments", exact=False).fill("ironzone@okaxis")
    portal.get_by_role("button", name="Save details").click()
    portal.get_by_text("Saved").first.wait_for()

    app = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True).new_page()
    app.on("pageerror", lambda e: errors.append(f"app: {e}"))
    app.goto(APP + "/login")
    app.get_by_placeholder("e.g. ironzone").fill("demo")
    ins = app.locator("input:visible")
    ins.nth(1).fill(phone)
    ins.nth(2).fill(m["temp_password"])
    app.get_by_text("Log in", exact=True).last.click()
    app.get_by_text("Set your own password").first.wait_for()
    ins = app.locator("input:visible")
    ins.nth(0).fill(m["temp_password"]); ins.nth(1).fill("UpiTester123"); ins.nth(2).fill("UpiTester123")
    app.get_by_text("Save", exact=True).last.click()
    app.get_by_text("Balance due").first.wait_for()
    assert app.get_by_text("Pay now").count() == 0  # no Razorpay configured
    app.get_by_text("Pay by UPI").first.click()
    app.get_by_text("I've paid").first.wait_for()
    app.locator("input:visible").first.fill("412345678901")
    app.get_by_text("I've paid").first.click()
    app.get_by_text("waiting for the gym to confirm").first.wait_for()
    app.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/upi_member_waiting.png", full_page=True)

    portal.goto(PORTAL + "/dashboard/")
    portal.get_by_text("UPI payments to confirm").first.wait_for()
    portal.goto(PORTAL + "/payments/?tab=upi")
    portal.get_by_text("412345678901").first.wait_for()
    portal.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/upi_portal_confirm.png")
    portal.get_by_role("button", name="Received").first.click()
    portal.get_by_text("Payment confirmed").first.wait_for()

    # (web build keeps the session in memory, so switch tabs instead of reloading the page)
    app.get_by_text("Profile").last.click()
    app.get_by_text("Home").last.click()
    app.get_by_text("days left").first.wait_for()
    assert app.get_by_text("Balance due").count() == 0
    b.close()

print("errors:", errors or "none")
sys.exit(1 if errors else 0)
