# Features

| Feature | Phase | Status |
|---|---|---|
| Multi-tenant gyms, SaaS plans (Starter/Pro modules), suspend | 1 | ✅ |
| Login, JWT, must-change password, session kill on password change | 1 | ✅ |
| Login rate limits (IP / account+IP / account) + DB lockout | 1 | ✅ |
| Roles + per-staff extra permissions | 1 | ✅ |
| Members CRUD, search, pagination, soft delete | 1 | ✅ |
| Membership plans, sell / renew | 1 | ✅ |
| Check-ins (one per day, active & not frozen), owner dashboard | 1 | ✅ |
| Audit log + request gate | 1 | ✅ |
| Part payments, dues list, discounts, complimentary | 2 | ✅ |
| Freeze / unfreeze (per-plan limit), cancel, refunds | 2 | ✅ |
| Razorpay (per-gym encrypted keys, verify, webhook) | 2 | ✅ built, ⏸ not enabled yet |
| Pay / renew links + payment page (no login) | 2 | ✅ built, ⏸ needs Razorpay |
| GST tax invoice / receipt | 2 | ✅ |
| Excel import (dry run, credentials sheet) | 2 | ✅ |
| Gym settings | 2 | ✅ |
| Member ID card (app, printable, daily-rotating QR, reissue) | 6 | ✅ |
| Visit streaks & badges | 6 | ✅ |
| Referral rewards | 6 | ✅ |
| Personal-training packages | 6 | ✅ |
| Direct UPI payments (QR / pay-by-UPI + staff confirm, no gateway) | 2 | ✅ |
| Daily job: expiry, freezes, reminders via one-tap wa.me links, birthdays | 2 | ✅ (auto-send via WhatsApp Business API ⏸ later) |
| Classes, bookings, waitlist, trainer attendance | 3 | ✅ |
| Trainer assignment, workout & diet plans, body measurements / BMI | 3 | ✅ |
| Leads + follow-ups + convert | 4 | ✅ |
| Staff attendance, salary, payroll | 4 | ✅ |
| Audit view, Excel reports | 4 | ✅ |
| Cloudinary signed uploads, Render blueprint, cron workflow, load test | 5 | ✅ |
| Mobile app (members + staff + trainers, English/Hindi) | 2–5 | ✅ |
| Web admin portal (owners + platform admin) | 2–5 | ✅ |
| Hindi UI | — | ✅ mobile app (portal English) |
| Biometric device integration | — | ⏳ needs device vendor SDK |

## Themes
Seven looks: **Blaze** (orange), **Ocean**, **Forest**, **Rose** (light) and **Midnight** (lime), **Iron** (red), **Royal** (purple) (dark).
- The gym owner sets the default for everyone in **Settings → Look & feel** (saved as `branding.theme`).
- Anyone can override it for themselves: **Profile → Theme** in the app, or the swatches at the bottom of the portal sidebar. "Use gym default" goes back.
- The choice is kept on that device/browser only. Printed ID cards always stay white.
- App: `mobile/src/lib/theme.tsx` (palettes) + `useTheme()` in `components/ui.tsx`. Portal: CSS variables per `[data-theme]` in `globals.css`, `src/lib/theme.tsx`.
