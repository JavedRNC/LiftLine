"""Printable HTML receipt / GST tax invoice for a payment (prices are GST-inclusive)."""
import html
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from ..models import Gym, Member, Membership, MembershipPlan, Payment, PaymentStatus
from .paylinks import rupees


def gst_split(amount_paise: int, rate_bp: int) -> dict:
    """Split a GST-inclusive amount into taxable value + CGST + SGST (intra-state)."""
    taxable = round(amount_paise * 10000 / (10000 + rate_bp))
    gst = amount_paise - taxable
    cgst = gst // 2
    return {"taxable": taxable, "cgst": cgst, "sgst": gst - cgst, "gst": gst}


ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
        "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
        "Eighteen", "Nineteen"]
TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _two(n: int) -> str:
    return ONES[n] if n < 20 else (TENS[n // 10] + (" " + ONES[n % 10] if n % 10 else ""))


def _three(n: int) -> str:
    h, r = divmod(n, 100)
    return ((ONES[h] + " Hundred" + (" " if r else "")) if h else "") + (_two(r) if r else "")


def words_inr(paise: int) -> str:
    """Indian numbering: 1,23,45,678 -> One Crore Twenty Three Lakh …"""
    rupees_, p = divmod(paise, 100)
    if rupees_ == 0:
        out = "Zero"
    else:
        parts = []
        crore, rupees_ = divmod(rupees_, 10_000_000)
        lakh, rupees_ = divmod(rupees_, 100_000)
        thousand, rupees_ = divmod(rupees_, 1000)
        if crore:
            parts.append(_three(crore) + " Crore")
        if lakh:
            parts.append(_two(lakh) + " Lakh")
        if thousand:
            parts.append(_two(thousand) + " Thousand")
        if rupees_:
            parts.append(_three(rupees_))
        out = " ".join(parts)
    return f"Rupees {out}" + (f" and {_two(p)} Paise" if p else "") + " Only"


def render(db: Session, pay: Payment) -> str:
    gym = db.get(Gym, pay.gym_id)
    member = db.get(Member, pay.member_id)
    ms = db.get(Membership, pay.membership_id) if pay.membership_id else None
    plan = db.get(MembershipPlan, ms.membership_plan_id) if ms else None
    e = html.escape
    when = pay.paid_at.astimezone(ZoneInfo(gym.timezone)) if pay.paid_at and pay.paid_at.tzinfo \
        else pay.paid_at
    title = "Tax Invoice" if gym.gstin else "Payment Receipt"
    desc = f"{plan.name} membership ({ms.start_date:%d %b %Y} – {ms.end_date:%d %b %Y})" if ms else "Payment"
    if pay.pt_subscription_id:
        from ..models import PTPackage, PTSubscription
        sub = db.get(PTSubscription, pay.pt_subscription_id)
        pkg = db.get(PTPackage, sub.package_id)
        desc = f"Personal training: {pkg.name} ({sub.sessions_total} sessions, till {sub.end_date:%d %b %Y})"

    tax_rows = ""
    if gym.gstin:
        t = gst_split(pay.amount_paise, gym.gst_rate_bp)
        half = gym.gst_rate_bp / 200
        tax_rows = (f"<tr><td>Taxable value</td><td>{rupees(t['taxable'])}</td></tr>"
                    f"<tr><td>CGST @ {half:g}%</td><td>{rupees(t['cgst'])}</td></tr>"
                    f"<tr><td>SGST @ {half:g}%</td><td>{rupees(t['sgst'])}</td></tr>")
    status_note = ""
    if pay.status == PaymentStatus.REFUNDED:
        status_note = '<p class="stamp">REFUNDED</p>'
    elif pay.status != PaymentStatus.PAID:
        status_note = f'<p class="stamp">{e(pay.status.upper())}</p>'
    balance = (f"<p>Balance due on this membership: <b>{rupees(ms.balance_paise)}</b></p>"
               if ms and ms.balance_paise else "")
    if pay.pt_subscription_id and sub.balance_paise:
        balance = f"<p>Balance due on this package: <b>{rupees(sub.balance_paise)}</b></p>"

    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} {e(pay.invoice_no or '')}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:24px auto;padding:0 16px;color:#111}}
header{{display:flex;justify-content:space-between;border-bottom:2px solid #111;padding-bottom:12px}}
h1{{margin:0;font-size:22px}} table{{width:100%;border-collapse:collapse;margin:16px 0}}
td,th{{border:1px solid #ccc;padding:8px;text-align:left}} td:last-child{{text-align:right}}
.total td{{font-weight:700}} .muted{{color:#555;font-size:13px}}
.stamp{{color:#c00;font-weight:800;font-size:22px;border:3px solid #c00;display:inline-block;padding:4px 10px}}
@media print{{button{{display:none}}}}</style></head><body>
<header><div><h1>{e(gym.name)}</h1><div class="muted">{e(gym.address or '')}<br>{e(gym.phone or '')}
{('<br>GSTIN: ' + e(gym.gstin)) if gym.gstin else ''}</div></div>
<div style="text-align:right"><b>{e(title)}</b><br>No: {e(pay.invoice_no or '-')}<br>
Date: {when:%d %b %Y}</div></header>
<p><b>Billed to:</b> {e(member.name)} · {e(member.phone)}</p>
<table><tr><th>Description</th><th>Amount</th></tr>
<tr><td>{e(desc)}</td><td>{rupees(pay.amount_paise)}</td></tr>{tax_rows}
<tr class="total"><td>Total paid ({e(pay.method.upper())})</td><td>{rupees(pay.amount_paise)}</td></tr></table>
<p class="muted">{e(words_inr(pay.amount_paise))}</p>{balance}{status_note}
<p class="muted">This is a computer-generated document. Generated by LiftLine.</p>
<button onclick="print()">Print / Save as PDF</button></body></html>"""
