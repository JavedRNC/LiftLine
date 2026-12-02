"""Smoke-test the mobile app's web build: desk flow + member flow."""
import os, random, sys
from playwright.sync_api import sync_playwright

BASE = os.environ.get("E2E_BASE", "http://localhost:3078")
errors = []

def login(page, login_id, password):
    page.goto(BASE + "/login")
    page.get_by_placeholder("e.g. ironzone").fill("demo")
    boxes = page.locator("input:visible")
    boxes.nth(1).fill(login_id)
    boxes.nth(2).fill(password)
    page.get_by_text("Log in", exact=True).last.click()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and "favicon" not in m.text and errors.append(f"console: {m.text}"))

    # ---- desk: add member, sell, take payment, check in
    login(page, "desk", "DemoPass123!")
    page.get_by_text("Today's check-ins").first.wait_for()
    page.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/m_desk_dash.png")
    page.get_by_role("tab", name="Members").click() if page.get_by_role("tab", name="Members").count() else page.get_by_text("Members").last.click()
    page.get_by_text("+ Add member").click()
    phone = f"98{random.randint(10000000, 99999999)}"
    inputs = page.locator("input:visible")
    page.wait_for_timeout(500)
    inputs.nth(0).fill("Kiran Rao")
    inputs.nth(1).fill(phone)
    page.get_by_text("Save", exact=True).last.click()
    page.get_by_text("Temporary password (share once)").wait_for()
    temp = page.locator("text=/^(?=.*[A-Za-z])[A-Za-z0-9]{10}$/").first.inner_text()
    page.get_by_text("Sell plan", exact=True).last.click()
    page.get_by_text("Monthly · ₹1,500").first.wait_for()
    page.get_by_text("Monthly · ₹1,500").first.click()
    page.get_by_text("Sell plan", exact=True).last.click()
    page.get_by_text("Balance due: ₹2,000").wait_for()
    page.get_by_text("Take payment", exact=True).last.click()
    page.get_by_text("Payment saved").wait_for()
    page.locator('[role="button"]:visible', has_text="Check-in").first.click()
    page.get_by_text("Checked in").first.wait_for()
    page.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/m_desk_member.png", full_page=True)

    # ---- member: first login, password change, home
    ctx2 = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    m = ctx2.new_page()
    m.on("pageerror", lambda e: errors.append(f"member pageerror: {e}"))
    page = m
    login(m, phone, temp)
    m.get_by_text("Set your own password").first.wait_for()
    ins = m.locator("input:visible")
    ins.nth(0).fill(temp); ins.nth(1).fill("MemberPass123"); ins.nth(2).fill("MemberPass123")
    m.get_by_text("Save", exact=True).last.click()
    m.get_by_text("Hi, Kiran").wait_for()
    m.get_by_text("days left").first.wait_for()
    assert m.get_by_text("Pay now").count() == 0  # no online payments configured
    m.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/m_member_home.png", full_page=True)
    m.get_by_text("Classes").last.click()
    m.get_by_text("Nothing here yet").first.wait_for()
    m.get_by_text("Progress").last.click()
    ins = m.locator("input:visible")
    m.wait_for_timeout(500)
    ins.nth(0).fill("72.5"); ins.nth(1).fill("175")
    m.get_by_text("Save", exact=True).last.click()
    m.get_by_text("BMI 23.7").first.wait_for()
    m.get_by_text("Profile").last.click()
    m.get_by_text("₹2,000").first.wait_for()
    m.get_by_text("भाषा: हिन्दी").first.click()
    m.get_by_text("प्रोफ़ाइल").first.wait_for()
    m.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/m_member_profile_hi.png", full_page=True)
    b.close()

print("errors:", errors or "none")
sys.exit(1 if errors else 0)
