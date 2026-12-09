# Deploying LiftLine

Branches: `dev` → `test` (QA) → `main` (prod). Prod is deployed only from a fully green `test`.

## 1. Database — Neon
1. Create a project at neon.tech (region: Singapore/Mumbai closest to India).
2. Create two databases: `liftline_test` and `liftline_prod`.
3. Copy each connection string (`postgresql://…?sslmode=require`).

## 2. API — Render
1. Render → New → Blueprint → this repo (uses `render.yaml`). For QA create a second service
   from the `test` branch the same way.
2. Fill the `sync: false` values:
   - `DATABASE_URL` — the Neon string
   - `ENCRYPTION_KEY` — `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`
     (**store it safely; losing it makes saved Razorpay keys unreadable**)
   - `PUBLIC_BASE_URL` — the service's https URL
   - `CORS_ORIGINS` — the portal's URL
   - `SUPERADMIN_LOGIN` / `SUPERADMIN_PASSWORD` — first boot creates the super admin (must change
     password at first login). Remove `SUPERADMIN_PASSWORD` afterwards.
3. Free plan sleeps after ~15 min idle (≈1 min cold start). Upgrade to Starter before launch.
4. Forgotten super-admin password: set `ADMIN_RESET_PASSWORD`, redeploy once, then delete the var.

## 3. Daily job
Repo → Settings → Secrets → Actions: add `LIFTLINE_API_URL` and `LIFTLINE_CRON_TOKEN`
(copy `CRON_TOKEN` from Render). `.github/workflows/daily-job.yml` runs at 06:00 IST.

## 4. Razorpay (per gym) — later, optional
Each gym owner creates a Razorpay account, then in LiftLine settings saves Key ID, Key Secret and
a Webhook Secret. In Razorpay → Webhooks add
`https://<api>/api/webhooks/razorpay/<gym_code>` with events `payment.captured`, `payment.failed`,
`order.paid`, using the same webhook secret.

## 5. WhatsApp Business API — later, optional
Without it, reminders are one-tap wa.me links. For automatic sending: Meta Business → WhatsApp
Cloud API → create an approved template named `membership_reminder` with one body variable
`{{1}}`; set `WHATSAPP_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID`.

## 6. Media
Create a free Cloudinary account and set `CLOUDINARY_URL`.

## 7. Before launch
- Run `tools/loadtest.py` against the test service at the expected morning peak.
- Size the Render plan so login (bcrypt) keeps up — ≥1 vCPU for hundreds of logins at once.
- Turn on Neon backups / point-in-time restore.

> **Just want a demo?** See [demo.md](demo.md) — one free Render service, no database account.
> The production steps below use `deploy/render-prod.yaml` (copy it to the repo root as `render.yaml`).
