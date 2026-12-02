"""Signed payment links members can open from a WhatsApp message (no login needed).

Two kinds:
  pay   -> pay the outstanding balance of an existing membership
  renew -> buy the next period of a plan (creates the pending membership on first use)

Tokens are JWTs with typ=pay|renew and NO password stamp, so they can never be used as login
tokens; the auth decoder requires `ps` and these tokens never carry it.
"""
import html
import json
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, status

from ..config import get_settings

ALG = "HS256"
LINK_DAYS = 10


def make_token(kind: str, gym_id: int, *, membership_id: int | None = None,
               member_id: int | None = None, plan_id: int | None = None,
               days: int = LINK_DAYS) -> tuple[str, datetime]:
    exp = datetime.now(timezone.utc) + timedelta(days=days)
    payload = {"typ": kind, "gym": gym_id, "exp": exp}
    if membership_id:
        payload["ms"] = membership_id
    if member_id:
        payload["mem"] = member_id
    if plan_id:
        payload["plan"] = plan_id
    return jwt.encode(payload, get_settings().secret_key, algorithm=ALG), exp


def parse_token(token: str) -> dict:
    try:
        data = jwt.decode(token, get_settings().secret_key, algorithms=[ALG],
                          options={"require": ["typ", "gym", "exp"]})
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This payment link is invalid or has expired")
    if data["typ"] not in ("pay", "renew"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This payment link is invalid or has expired")
    return data


def url_for(token: str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/pay/{token}"


def rupees(paise: int) -> str:
    r, p = divmod(paise, 100)
    s = f"{r:,}"
    return f"₹{s}" + (f".{p:02d}" if p else "")


def render_page(token: str, *, gym_name: str, member_name: str, plan_name: str,
                amount_paise: int, period: str, payable: bool, message: str = "",
                nonce: str = "") -> str:
    e = html.escape
    button = (f'<button id="pay">Pay {e(rupees(amount_paise))}</button>' if payable
              else f'<p class="muted">{e(message or "Nothing to pay right now.")}</p>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>Pay — {e(gym_name)}</title>
<style>
 body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f4f5f7;margin:0;
   display:flex;min-height:100vh;align-items:center;justify-content:center;color:#1d2433}}
 .card{{background:#fff;border-radius:16px;box-shadow:0 4px 24px rgba(0,0,0,.08);padding:28px;
   width:min(92vw,380px)}}
 h1{{font-size:20px;margin:0 0 4px}} .muted{{color:#6b7280;font-size:14px}}
 dl{{display:grid;grid-template-columns:auto 1fr;gap:8px 16px;margin:20px 0}}
 dt{{color:#6b7280}} dd{{margin:0;text-align:right;font-weight:600}}
 button{{width:100%;padding:14px;border:0;border-radius:10px;background:#e8590c;color:#fff;
   font-size:16px;font-weight:700;cursor:pointer}}
 #msg{{margin-top:14px;text-align:center;font-weight:600}}
</style></head>
<body><div class="card">
 <h1>{e(gym_name)}</h1><div class="muted">Membership payment</div>
 <dl><dt>Member</dt><dd>{e(member_name)}</dd><dt>Plan</dt><dd>{e(plan_name)}</dd>
 <dt>Period</dt><dd>{e(period)}</dd><dt>Amount</dt><dd>{e(rupees(amount_paise))}</dd></dl>
 {button}<div id="msg"></div>
 <p class="muted" style="margin-top:18px;text-align:center">Secure payment by Razorpay · LiftLine</p>
</div>
<script nonce="{nonce}" src="https://checkout.razorpay.com/v1/checkout.js"></script>
<script nonce="{nonce}">
const T = {json.dumps(token)};
const msg = t => document.getElementById('msg').textContent = t;
const btn = document.getElementById('pay');
if (btn) btn.onclick = async () => {{
  btn.disabled = true; msg('Starting payment…');
  const r = await fetch('/api/pay/' + T + '/order', {{method: 'POST'}});
  const o = await r.json();
  if (!r.ok) {{ msg(o.detail || 'Could not start payment'); btn.disabled = false; return; }}
  const rz = new Razorpay({{
    key: o.key_id, amount: o.amount_paise, currency: o.currency, order_id: o.order_id,
    name: o.name, description: o.description,
    prefill: {{name: o.prefill_name, contact: o.prefill_contact}},
    handler: async (res) => {{
      msg('Confirming…');
      const v = await fetch('/api/pay/' + T + '/verify', {{method: 'POST',
        headers: {{'Content-Type': 'application/json'}}, body: JSON.stringify(res)}});
      const d = await v.json();
      msg(v.ok ? 'Payment received. Receipt: ' + d.invoice_no : (d.detail || 'Verification failed'));
      if (v.ok) btn.remove(); else btn.disabled = false;
    }},
    modal: {{ondismiss: () => {{ msg(''); btn.disabled = false; }}}}
  }});
  rz.open();
}};
</script></body></html>"""
