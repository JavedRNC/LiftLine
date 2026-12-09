# Showcase demo — setup and logins

A free demo of LiftLine with a realistic, busy gym (**Iron Zone Fitness**) for showing to gym owners.

| Piece | Where it runs | Cost |
|---|---|---|
| API + showcase data | Render free web service `liftline-demo` (from `render.yaml`) | Free |
| Website | GitHub Pages: `https://javedrnc.github.io/LiftLine/` | Free |
| Web portal | GitHub Pages: `https://javedrnc.github.io/LiftLine/portal/` | Free |
| Phone app | APK from GitHub Releases → `android-latest` | Free |

No database account is needed: the demo keeps its data in a SQLite file and rebuilds the
showcase gym, with fresh dates, every time the server starts. Free Render instances sleep after
15 idle minutes, so the first request after a break takes ~1 minute (open the portal a few minutes
before a meeting). Anything a prospect changes is undone on the next restart.

## One-time setup (about 10 minutes)

1. **Render** — sign up at render.com with your GitHub account → **New → Blueprint** → choose the
   LiftLine repo → Render reads `render.yaml` and asks for **DEMO_PASSWORD**: pick one (8+ characters)
   and keep it private → **Apply**. The first build takes ~5 minutes. Check
   `https://liftline-demo.onrender.com/` shows `{"ok": true…}`.
   If Render gives the service a different address, set it in GitHub (step 3).
2. **GitHub Pages** — repo **Settings → Pages → Build and deployment → Source: GitHub Actions**.
   Then **Actions → site-pages → Run workflow** once. The portal appears at
   `https://javedrnc.github.io/LiftLine/portal/`.
3. *(Only if Render's address differs from `liftline-demo.onrender.com`)* — repo **Settings →
   Secrets and variables → Actions → Variables**: add `LIFTLINE_DEMO_API_URL` (portal) and
   `LIFTLINE_API_URL` (APK) with the real address, then re-run **site-pages** and **android-apk**;
   and in Render change `PUBLIC_BASE_URL` to it.
4. **Phone** — install the APK from the `android-latest` release.

## Logins (gym code `demo`, password = your DEMO_PASSWORD)

| Who | Login ID | Show this |
|---|---|---|
| Owner | `owner` | Portal dashboard, revenue, dues, reports, payroll, settings & themes |
| Manager | `manager` | Same minus payroll/settings |
| Front desk | `desk` / `desk2` | Check-in scanner, take payments, UPI confirmations, reminders |
| Trainer | `trainer` (Vikram), `trainer2` (Neha), `trainer3` (Arif) | My members, workout/diet plans, PT sessions, class attendance |
| Member | `9990000001` (Rohan Mehta) | Phone app: gym pass, 8-day streak, workout with rest timer, progress chart, PT 6/12 |

## What's in the showcase gym

- ~165 members joined over 14 months; ~85 active, some expired, 3 frozen, renewals due this week.
- ~320 payments (UPI/cash/card) with GST invoices; part-paid dues; 2 UPI payments waiting for the desk.
- ~5,000 check-ins with morning/evening peaks (Sundays off) — today's count depends on the time of day.
- Weekly timetable: Yoga, HIIT, Zumba, Spin, Strength Basics, Boxing — past attendance, upcoming bookings, a full class with waitlist.
- 3 trainers, ~28 trainees with workout + diet plans and monthly body measurements; 12 PT clients.
- 28 enquiries (new/trial/converted/lost) with follow-ups due; staff attendance and two months of payroll.
- Referral rewards, birthdays today, WhatsApp reminders queued for today.

Phone numbers are in the unallocated 5-series and the UPI ID uses a handle no bank owns, so
tapping a WhatsApp link or scanning a demo UPI QR can never reach a real person or move money.

## A 10-minute demo flow

1. Portal as **owner**: dashboard → Members → open a member (pass, history, PT) → Payments (dues, UPI to confirm) → Classes → Reports → Settings → switch theme.
2. Phone as **member** `9990000001`: home (pass + ring + streak) → Plans (tick sets, rest timer) → Progress → Classes (book).
3. Phone as **desk**: Check-in → search "Rohan" → welcome screen. Dashboard → confirm a UPI payment.
4. Phone as **trainer**: PT → mark session done.

Regenerate locally: `SEED_DEMO=true DEMO_PASSWORD=… DATABASE_URL=sqlite:///demo.db uvicorn app.main:create_app --factory`.
