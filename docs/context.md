# Context — LiftLine (gym management app)

Multi-tenant SaaS gym platform. Full blueprint: [architecture.md](architecture.md).
API reference: [api.md](api.md). Deploying: [deploy.md](deploy.md).

## Status
- **Backend Phases 1–5: done.** Auth, tenancy, members, plans, memberships, payments (offline +
  Razorpay), pay/renew links, GST invoices, Excel import, reminders + daily job, classes, programs,
  leads, staff attendance & payroll, audit, Excel reports, media signing. Tests green on SQLite and
  Postgres 16 (run `pytest`).
- **Apps:** mobile app (`mobile/`, Expo SDK 58) and web portal (`portal/`, Next.js static export) done; typecheck + lint + build clean, browser smoke tests pass (`tools/e2e/`). Not yet tried on a physical phone.
- **Not deployed yet.** Nothing has gone to Render/Neon; `main` has never been deployed.

## Deferred for now (owner's decision, 2 Dec 2026)
- **Razorpay and WhatsApp Business API are not being set up yet.** The code stays, but nothing
  depends on it: with no Razorpay keys, `GET /gym` returns `online_payments: false`, the apps hide
  every "pay online" / payment-link button, member self-service links return 400 "pay at the desk",
  and reminders use desk wording with no payment link. Without WhatsApp API creds, reminders are
  one-tap `wa.me` links that staff send. Turning either on later needs only keys, no code change.

## Direct UPI payments (no gateway, added 2 Dec 2026)
- The gym owner saves a UPI ID in Settings — the only setup, and it's on the gym's side.
- Member app: "Pay by UPI" opens Google Pay / PhonePe / Paytm with the amount filled in (or shows
  a QR), then "I've paid" (optional UPI reference) creates a **claim**: a `upi` payment in status
  `created`. A claim never activates anything; staff confirm it ("Received") after seeing the money,
  or reject it. One open claim per membership.
- Desk: "Show UPI QR" in the app and portal for the member to scan; record it as a UPI payment.
- Offline reminders mention the UPI ID when one is set.

## ID card, streaks, referrals, PT (2 Dec 2026)
- **ID card:** every member gets a per-gym number (`DEMO-00012`). The app card's QR is
  `liftline:m:<gym>:<id>:<YYYYMMDD>:<hmac>` and works only on that gym-local day (screenshots go
  stale). Printed cards carry `liftline:c:<gym>:<card_code>` (random, 16 chars); "Reissue" makes a
  new code and the old card stops working. `POST /checkins {qr}` accepts both. Portal `/cards/`
  prints A4 sheets of CR80 cards (or single cards for a PVC printer).
- **Streaks & badges:** computed from check-ins, nothing stored. Weekly off days don't break a
  streak; not having visited yet today doesn't either.
- **Referrals:** 6-char code per member. Reward (`referral_reward_days`, default 7, 0 = off) is
  given once per referred member, only when their FIRST membership is FULLY paid, and only if the
  referrer is still a member. Days extend the referrer's latest live plan, else wait as credit
  for their next plan.
- **PT packages:** catalog (sessions, validity, price) under Plans; sold with an optional trainer;
  paid like memberships (part payments OK, overpay flagged, refunds); sessions ticked off by the
  member's own trainer or the desk, within validity, once paid, with a 30-minute double-tap guard;
  same-day undo by that trainer, any time by a manager; expired by the daily job.

## Code/security review fixes (2 Dec 2026)
Excel exports never write formulas · staff can't create accounts more powerful than themselves ·
import and webhook run in the threadpool · removed members can rejoin with the same phone (old
login renamed `…~removedN`) · unpaid sales whose period has passed are auto-cancelled by the daily
job, and the desk can cancel an unpaid sale · gym settings/branding/logo are type-checked and
templates use safe `{placeholder}` substitution (no `str.format`) · phone change moves the app
login and rejects duplicates · overpayments are recorded but flagged `OVERPAID` + audited · one
check-in per member per day enforced in the DB · `TRUST_PROXY` defaults to false (true on Render) ·
login lockout uses the same threshold as the per-account limiter (25 / 15 min) so real and fake
accounts look identical · photos must come from our Cloudinary account · staff pay links refused
when online payments are off · pay page has a nonce CSP · a full refund puts the membership back
to unpaid · invoice year uses gym-local time · demo seeding refused in prod · portal: CSP headers
(`vercel.json`, `public/_headers`), managers see the staff list, members' portal sessions are cleared.

## Decisions
- **Login = gym code + login ID + password.** `login_id` is unique per gym, so the same phone can
  be a member at two gyms. Super admin logs in without a gym code.
- **Money in paise** (integers). ₹1,500 = `150000`.
- **`end_date` is inclusive**: a 30-day plan from 1 Dec is valid through 30 Dec.
- **Joining fee** only on a member's first-ever membership; never on imports or renewals.
- **Renewal** starts the day after the latest live membership ends; overlaps are rejected (409).
- **Membership states:** `pending_payment → active → expired | frozen | cancelled` (transition
  table in `services/memberships.py`). Complimentary (due = 0) is active immediately.
- **Part payments allowed.** A membership activates on its first payment, unless the gym sets
  `activate_on_partial: false` (then only when fully paid). Every payment gets its own invoice
  number `GYMCODE-YYYY-NNNNN`, allocated under a row lock.
- **Discounts** need `memberships:manage` (owner/manager), are stored on the membership and audited.
- **Freeze** extends `end_date` by the frozen days; limit per plan (`max_freeze_days`, default 0 =
  no freezes). Check-in is refused while frozen. Unfreezing early gives unused days back.
- **Refunds** are owner-only and mark the payment refunded (the money goes back outside LiftLine).
- **Razorpay:** each gym collects into its own Razorpay account. Key secret + webhook secret are
  Fernet-encrypted with `ENCRYPTION_KEY`. A payment becomes paid only after the server checks the
  checkout signature or a signed webhook (with an amount check). `settle()` is idempotent.
- **Pay/renew links** are signed JWTs (`typ=pay|renew`, 10 days) that can never act as login
  tokens. Renew links create the pending membership only when the member starts paying.
- **GST:** prices are GST-inclusive; invoice shows taxable value + CGST/SGST when a GSTIN is set.
- **Excel import** is all-or-nothing: any bad row rejects the file and lists every error.
- **Reminders:** daily job at 06:00 IST (GitHub Actions → `POST /api/jobs/daily`). Without
  WhatsApp Business API creds, reminders are queued as one-tap `wa.me` links for the desk; with
  creds they're sent automatically. Never more than one per member per kind per day; skipped if
  already renewed.
- **Classes/programs are Pro features** (`SaaSPlan.modules`); Starter gets 402.
- **Trainers** can only write programs for members assigned to them.
- **Payroll:** days without an attendance record count as absent; `weekly_off` days are excluded;
  paid leaves per month are configurable; paid payroll rows are never recomputed.
- **Media** never touches the API: the app gets a signed Cloudinary upload, then saves the URL,
  which must be in the gym's own Cloudinary folder.
- **Temp passwords** are returned once (create/import) and never logged.
- **Starter plan caps active members at 200**; Pro is unlimited.
- **Cross-tenant access returns 404.**
- Schema: no production DB exists yet, so Phase 2–4 columns were added directly to the models.
  From the first deploy on, every change to an existing table goes in `migrate.py` MIGRATIONS.

## Running locally
```bash
cd backend
pip install -r requirements-dev.txt
cp .env.example .env      # SEED_DEMO=true and a DEMO_PASSWORD for demo logins
uvicorn app.main:create_app --factory --reload
pytest                                     # SQLite
TEST_DATABASE_URL=postgresql://... pytest  # Postgres
```
Demo logins (gym code `demo`): `owner`, `manager`, `desk`, `trainer`, member `9990000001`.
