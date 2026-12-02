import os, random, re, sys
from playwright.sync_api import sync_playwright

BASE = os.environ.get("E2E_BASE", "http://localhost:3077")
errors = []

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None, args=["--no-sandbox"])
    page = b.new_page(viewport={"width": 1280, "height": 900})
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and errors.append(f"console: {m.text}"))

    page.goto(f"{BASE}/login/")
    page.get_by_label("Gym code", exact=True).fill("demo")
    page.get_by_label("Login ID", exact=True).fill("owner")
    page.get_by_label("Password", exact=True).fill("DemoPass123!")
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url("**/dashboard/")
    page.get_by_text("Active members").wait_for()
    page.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/dashboard.png")

    # add a member
    page.get_by_role("link", name="Members", exact=True).click()
    page.get_by_role("button", name="+ Add member").click()
    page.get_by_label("Name", exact=True).fill("Asha Verma")
    page.get_by_label("Phone", exact=True).fill(f"98765{random.randint(10000, 99999)}")
    page.get_by_role("button", name="Save").click()
    page.get_by_text("Temporary password").wait_for()
    temp = page.locator("b.font-mono").inner_text()
    page.get_by_role("link", name=re.compile("Open member")).click()
    page.wait_for_url("**/members/view/**")

    # sell + pay part, then rest
    page.get_by_role("button", name="Add plan").wait_for()
    sel = page.locator("section", has_text="Sell / renew a plan").locator("select")
    val = sel.locator("option", has_text="Monthly —").first.get_attribute("value")
    sel.select_option(value=val)
    page.get_by_role("button", name="Add plan").click()
    page.get_by_text("Balance due: ₹2,000").wait_for()
    page.get_by_label("Amount (₹)", exact=True).fill("500")
    page.get_by_role("button", name="Record payment").click()
    page.get_by_text("Balance due: ₹1,500").wait_for()
    page.get_by_role("button", name="Record payment").click()  # empty amount = full balance
    page.get_by_text("Payment recorded").wait_for()
    page.get_by_role("button", name="Check in").click()
    page.get_by_text("Checked in").wait_for()
    page.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/member.png", full_page=True)

    for path, marker in [("/payments/", "Payments & dues"), ("/plans/", "Membership plans"),
                         ("/reminders/", "Today's reminders"), ("/classes/", "Classes"),
                         ("/leads/", "Enquiries"), ("/import/", "Import members"),
                         ("/staff/", "Staff & payroll"), ("/reports/", "Reports"),
                         ("/audit/", "Activity log"), ("/settings/", "Settings")]:
        page.goto(BASE + path)
        page.get_by_role("heading", name=marker).first.wait_for()
    page.goto(BASE + "/audit/")
    page.get_by_text("payment.take").first.wait_for()
    page.screenshot(path=os.environ.get("E2E_OUT", "/tmp") + "/audit.png")

    # settings save round-trip
    page.goto(BASE + "/settings/")
    page.get_by_label("GSTIN (leave empty if not registered)", exact=True).fill("09ABCDE1234F1Z5")
    page.get_by_role("button", name="Save details").click()
    page.get_by_text("Saved").first.wait_for()

    # dashboard reflects revenue
    page.goto(BASE + "/dashboard/")
    page.get_by_text("Revenue today").first.wait_for()
    assert page.locator("text=/^₹[1-9]/").count() > 0  # some revenue recorded today
    b.close()

print("temp password received:", bool(temp))
print("errors:", errors or "none")
sys.exit(1 if errors else 0)
