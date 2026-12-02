"""ID card, streaks, referrals and PT across the app and the portal."""
import json, os, random, sys, urllib.request
from playwright.sync_api import sync_playwright

PORTAL = os.environ.get("E2E_PORTAL", "http://localhost:3077")
APP = os.environ.get("E2E_APP", "http://localhost:3078")
API = os.environ.get("E2E_API", "http://localhost:8077")
OUT = os.environ.get("E2E_OUT", "/tmp")
errors = []


def api(method, path, body=None, token=None):
    req = urllib.request.Request(API + "/api" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"null")


owner = api("POST", "/auth/login", {"gym_code": "demo", "login_id": "owner", "password": "DemoPass123!"})["access_token"]
desk = api("POST", "/auth/login", {"gym_code": "demo", "login_id": "desk", "password": "DemoPass123!"})["access_token"]
api("POST", "/pt/packages", {"name": "PT 12", "sessions": 12, "validity_days": 60, "price_paise": 600000}, owner)
phone = f"96{random.randint(10000000, 99999999)}"
m = api("POST", "/members", {"name": "Card Tester", "phone": phone}, owner)
mid = m["member"]["id"]
plans = api("GET", "/plans", token=owner)
ms = api("POST", "/memberships", {"member_id": mid, "plan_id": next(p["id"] for p in plans if p["name"] == "Monthly")}, owner)
api("POST", "/payments", {"membership_id": ms["id"], "method": "cash", "amount_paise": ms["amount_due_paise"]}, owner)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
    # ---- member app: ID card + referral + check in with the card's QR
    app = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True).new_page()
    app.on("pageerror", lambda e: errors.append(f"app: {e}"))
    app.goto(APP + "/login")
    app.get_by_placeholder("e.g. ironzone").fill("demo")
    ins = app.locator("input:visible")
    ins.nth(1).fill(phone); ins.nth(2).fill(m["temp_password"])
    app.get_by_text("Log in", exact=True).last.click()
    app.get_by_text("Set your own password").first.wait_for()
    ins = app.locator("input:visible")
    ins.nth(0).fill(m["temp_password"]); ins.nth(1).fill("CardTester123"); ins.nth(2).fill("CardTester123")
    app.get_by_text("Save", exact=True).last.click()
    app.get_by_text("QR valid today only").first.wait_for()
    app.get_by_text("DEMO-").first.wait_for()

    member_token = api("POST", "/auth/login", {"gym_code": "demo", "login_id": phone, "password": "CardTester123"})["access_token"]
    qr = api("GET", "/me/card", token=member_token)["qr"]
    assert api("POST", "/checkins", {"qr": qr}, desk)["method"] == "qr"
    app.get_by_text("Profile").last.click()
    app.get_by_text("Refer a friend").first.wait_for()
    app.get_by_text("Home").last.click()
    app.get_by_text("1 day streak").first.wait_for()
    app.screenshot(path=f"{OUT}/engage_member_card.png", full_page=True)
    app.get_by_text("Progress").last.click()
    app.get_by_text("First workout").first.wait_for()

    # ---- portal: PT sell + pay + mark session, card print page
    portal = b.new_page(viewport={"width": 1280, "height": 1000})
    portal.on("pageerror", lambda e: errors.append(f"portal: {e}"))
    portal.goto(PORTAL + "/login/")
    portal.get_by_label("Gym code", exact=True).fill("demo")
    portal.get_by_label("Login ID", exact=True).fill("owner")
    portal.get_by_label("Password", exact=True).fill("DemoPass123!")
    portal.get_by_role("button", name="Log in").click()
    portal.wait_for_url("**/dashboard/")
    portal.goto(f"{PORTAL}/members/view/?id={mid}")
    portal.get_by_text("1-day streak").first.wait_for()
    sec = portal.locator("section", has_text="Personal training")
    sel = sec.locator("select").first
    sel.select_option(value=sel.locator("option", has_text="PT 12").first.get_attribute("value"))
    sec.get_by_role("button", name="Sell").click()
    portal.get_by_text("PT package added").first.wait_for()
    portal.locator("section", has_text="Personal training").get_by_role("button", name="Take ₹6,000").click()
    portal.get_by_text("Payment recorded").first.wait_for()
    portal.locator("section", has_text="Personal training").get_by_role("button", name="Mark session").click()
    portal.get_by_text("Session marked").first.wait_for()
    portal.get_by_text("11").first.wait_for()
    portal.screenshot(path=f"{OUT}/engage_portal_member.png", full_page=True)

    portal.goto(f"{PORTAL}/cards/?ids={mid}")
    portal.get_by_text("Card Tester").first.wait_for()
    portal.wait_for_timeout(500)
    portal.screenshot(path=f"{OUT}/engage_card_print.png")

    # ---- app: PT tab shows sessions left
    app.get_by_text("Plans").last.click()
    app.get_by_text("Personal training").last.click()
    app.get_by_text("11").first.wait_for()
    b.close()

print("errors:", errors or "none")
sys.exit(1 if errors else 0)
