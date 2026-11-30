# Gym Management App — Architecture & Design Patterns (build blueprint)

> Paste this whole file into a fresh chat as the starting context. It defines the stack, architecture,
> domain model, patterns, security, and build order so the new session can start building immediately
> and consistently. It is distilled from a production school-management app (FastAPI + React Native +
> Postgres on Render/Neon) and adapted to a gym. Treat every "MUST" as a hard requirement.

---

## 0. What we're building

A **multi-tenant SaaS gym-management platform**: one backend serves many gyms. Each gym has staff
(owner, manager, trainers, front-desk) and members. There is a **mobile app** (members + staff) and a
**web admin portal** (owner/manager). A super-admin (platform operator) onboards gyms.

Primary jobs the product does:
- Members: join, pay, check in, book classes, see their plan/expiry, workout & diet plans.
- Front-desk/manager: register members, take payments, mark check-ins, manage plans & classes.
- Owner: dashboards (revenue, active members, attendance, expiries), staff, settings.
- Super-admin: create gyms, set their SaaS plan, suspend, bill.

> If a single-gym (non-SaaS) build is wanted, keep the exact same model but hardcode one `gym_id` and
> hide the super-admin layer. Don't remove tenant scoping — it costs nothing and keeps the door open.

---

## 1. Tech stack (proven — do not swap without reason)

| Layer | Choice | Notes |
|---|---|---|
| Backend | **Python 3.12 + FastAPI + SQLAlchemy 2.x** | Pydantic v2 for schemas. Starlette under it. |
| DB | **PostgreSQL** (Neon free tier for dev/test) | SQLite only for local tests. |
| Migrations | Lightweight hand-rolled `migrate()` run at startup, or Alembic | Idempotent, runs on boot. |
| Auth | **JWT (HS256)** + **bcrypt** | Password-stamp in token (see §6). |
| Mobile app | **React Native (Expo)** + TypeScript | One app, role-aware screens. EAS for builds. |
| Web admin | **Next.js (React) + Tailwind** or React SPA | Reads the same REST API. |
| Payments | **Razorpay** (India) | Create-order + server-side signature verify. |
| Media (photos, QR, docs) | **Cloudinary** or **S3** | NOT local disk (hosts are ephemeral). |
| Hosting | **Render** (API) + **Neon** (DB) + **Vercel** (web) + **EAS** (app) | Free tiers to start. |
| CI/CD | **GitHub Actions** | tests → e2e → build, on branch pushes. |
| Branching | **dev → test (QA) → main (prod)** | Never deploy prod from an un-green QA. |

---

## 2. Repository structure

```
gym-app/
  backend/            FastAPI service (the API + admin logic)
    app/
      main.py         app factory, middleware order, startup (migrate + seed)
      db.py           engine, SessionLocal, pool config
      models.py       SQLAlchemy models (all tables)
      schemas.py      Pydantic request/response models
      auth.py         hashing, JWT, current_user / require() dependencies
      ratelimit.py    client_ip + limiter
      routers/        one file per domain (auth, members, memberships, checkins, classes, payments, admin…)
      services/       business logic (kept out of routers)
      seed.py         idempotent platform + demo seed
      migrate.py      startup migrations
    tests/            pytest (unit + endpoint + access-matrix + load)
    requirements.txt  pinned versions
    .env.example
    Dockerfile  docker-compose.yml
  mobile/             Expo React Native app (members + staff)
  portal/             Next.js web admin (owner/manager)
  tools/              seed/import/load-test scripts
  docs/               context.md, features.md, test-cases.md, api.md
  .github/workflows/  checks.yml, qa-e2e.yml, app-build.yml, deploy
```

---

## 3. Architecture principles (MUST follow)

1. **Multi-tenant by `gym_id`.** Every tenant-owned row has `gym_id`. Every query is scoped to the
   caller's gym. A member of gym A can never read gym B. Enforce in a dependency, not per-handler
   goodwill.
2. **Role + permission based access.** Roles: `super_admin, owner, manager, trainer, front_desk,
   member`. Fine-grained permissions (e.g. `members:edit`, `payments:take`, `plans:manage`) attached
   to staff roles. A `require(permission)` dependency gates each endpoint.
3. **Layered, thin routers.** Router → validates + calls a service → service does the work with models.
   No business logic in routers; no raw SQL string-building (use SQLAlchemy params).
4. **Config from environment.** `SECRET_KEY`, `DATABASE_URL`, `CORS_ORIGINS`, Razorpay keys, Cloudinary
   keys — all from env. **No secret in code, ever.** `.env.example` documents them.
5. **Idempotent startup.** `migrate()` then `seed_platform()` run on boot and are safe to run repeatedly.
6. **Soft delete + audit.** Destructive actions soft-delete (`active=False` / `deleted_at`) and write an
   **audit log** row (who, what, when, from which IP). Never hard-delete member/payment history.
7. **Everything the UI shows is data.** Settings, plans, class schedule, branding — editable from admin,
   nothing hardcoded.

---

## 4. Domain model (the gym-specific core)

Tables (all tenant rows carry `gym_id`, `created_at`, `updated_at`; money in minor units or Decimal):

**Platform / tenancy**
- `SaaSPlan` — the plan a *gym* is on (Starter/Pro), feature flags/limits (max members, modules).
- `Gym` — tenant: name, logo, address, phone, timezone, `saas_plan_id`, `suspended`, branding colors,
  settings (check-in method, currency, working hours).
- `User` — login identity: `gym_id` (null for super_admin), `login_id`/phone, `password_hash`, `role`,
  `permissions` (JSON for staff), `must_change_password`, `active`, `failed_logins`, `locked_until`.

**Members & memberships**
- `Member` — profile: name, phone, email, dob, gender, photo, emergency contact, `join_date`,
  health notes, `user_id` (if they log in). (A `Member` is the person; a `User` is their login.)
- `MembershipPlan` — the gym's sellable plans: name (Monthly/Quarterly/Annual/Day-pass), duration_days,
  price, joining_fee, description, `active`.
- `Membership` — a member's purchased plan: `member_id`, `membership_plan_id`, `start_date`, `end_date`,
  `status` (active/expired/frozen/cancelled), `freeze_days_used`. Renewal creates a new row.
- `Payment` / `Invoice` — `member_id`, `membership_id`, amount, method (cash/upi/card/razorpay), status
  (created/paid/failed/refunded), `razorpay_order_id`, `razorpay_payment_id`, `invoice_no`, `taken_by`.

**Attendance & activity**
- `CheckIn` — `member_id`, `at`, `method` (qr/manual/biometric), `by` (staff who marked). The gym-floor
  turnstile/QR writes here. Enforce "membership active on that date".
- `ClassSession` — `trainer_id`, `title` (Yoga/HIIT/Zumba), `starts_at`, `ends_at`, `capacity`, `room`.
- `ClassBooking` — `class_session_id`, `member_id`, `status` (booked/attended/cancelled/waitlist).
- `TrainerAssignment` — member ↔ trainer (personal training), optional.

**Programs (optional modules)**
- `WorkoutPlan` + `WorkoutPlanItem`, `DietPlan` — assigned by trainer to member.
- `BodyMeasurement` — weight/BMI/measurements over time (member progress charts).

**Ops**
- `Lead` / `Enquiry` — walk-in / web enquiries + status (new/trial/converted/lost), Excel export.
- `StaffAttendance` + `Payroll` — for staff (optional, mirrors member attendance).
- `Notification` — push/SMS log (expiry reminders, dues).
- `AuditLog` — actor, action, entity, before/after summary, ip, at.

**Relationships that matter**
- `Gym 1—* MembershipPlan`, `Gym 1—* Member`, `Member 1—* Membership (history)`, `Membership 1—*
  Payment`, `Member 1—* CheckIn`, `ClassSession *—* Member` via `ClassBooking`.

---

## 5. Key workflows (build these end-to-end)

1. **Onboard a gym** (super-admin): create Gym + owner user (temp password, must-change). Optionally
   **bulk-import members from one Excel file** (name, phone, plan, start date) → creates members +
   memberships + login credentials; return a credentials sheet.
2. **Member join / renew**: pick plan → create Membership (start, end = start + duration) → take Payment
   (cash/UPI or Razorpay) → on paid, membership becomes active, invoice generated.
3. **Check-in**: scan member QR / search by phone → verify membership active today → write CheckIn →
   show today's count on the desk dashboard.
4. **Class booking**: member sees schedule → books a session if capacity left (else waitlist) → trainer
   marks attended.
5. **Expiry reminders**: daily job finds memberships ending in N days / expired → push/SMS + dashboard
   "expiring soon" list.
6. **Dashboards**: active members, today's check-ins, revenue (day/month), new joins, expiries, class fill.

---

## 6. Security (hard-won — implement exactly)

- **Passwords:** bcrypt. Cost **12** for user-chosen passwords; cost **8** for system-generated temp
  passwords (import). Never log or return a password.
- **must_change_password:** new/imported/reset accounts must set their own password at first login;
  until then block everything except the password-change + "who am I" endpoints.
- **JWT:** HS256 signed with `SECRET_KEY` (≥32 chars from env; refuse to boot on a default/short secret
  in prod). Pin `algorithms=["HS256"]` on decode (blocks alg:none / confusion). Put a **password stamp**
  (hash of current password_hash) in the token so changing a password invalidates all old sessions.
- **Rate limiting:** three tiers — per-IP (e.g. 30/5min), per-account+IP (5/15min), per-account global
  (25/15min). Generic failure message + a dummy-hash verify for nonexistent users (no enumeration, no
  timing signal).
- **Client IP (CRITICAL BUG TO AVOID):** behind a proxy (Render) take the client IP from the **last**
  entry of `X-Forwarded-For` (the proxy appends it). Do **not** trust `CF-Connecting-IP` unless you're
  actually behind Cloudflare (gate it behind an env flag) — otherwise an attacker rotates that header
  and walks straight past the per-IP login limit.
- **Tenant isolation:** the `gym_id` comes from the authenticated user, never from the request body.
- **CORS:** only the known web origin(s) from env. **Payments:** verify Razorpay signature server-side
  before marking paid — never trust the browser. **Audit** every money/role/permission change.

---

## 7. Concurrency & performance (hard-won — avoid the deadlock)

FastAPI runs sync dependencies and sync endpoints on a threadpool while the request holds its DB
connection across steps. **If concurrent requests exceed the DB pool size, every thread waits for a
connection while every connection is held by a request waiting for a thread → deadlock until pool
timeout, and it stays stuck after load stops.** Guard against it:

- Add a tiny **pure-ASGI request gate** (an `asyncio.Semaphore`, e.g. `MAX_ACTIVE=8`) as the innermost
  middleware. Waiters hold nothing; return 503 "busy" after a short wait or when a big backlog is
  already queued. Let `/` and OPTIONS bypass it.
- Pool: `pool_size=10, max_overflow=10, pool_timeout=10, pool_pre_ping=True, pool_recycle=300`. Keep
  `pool + overflow ≥ 2 × MAX_ACTIVE`.
- Release the DB connection **before** slow external calls (push/SMS/Razorpay HTTP).
- On a tiny CPU (Render free ≈ 0.1 vCPU) bcrypt is the bottleneck at login. A morning rush of hundreds
  of logins needs ≥1 real vCPU; size the plan to the gym's peak, and load-test before launch.

---

## 8. Hosting & ops caveats (Render + Neon free tier)

- **Render free web service** spins down after ~15 min idle (~1 min cold start) and has **no persistent
  disk** → uploaded photos/QRs vanish on redeploy. **Use Cloudinary/S3 for all media.**
- **Render free Postgres expires in ~30 days** → use **Neon** (free, no such expiry) via `DATABASE_URL`.
- Static files via WhiteNoise; `collectstatic`/build in the Docker image.
- Env vars hold every secret. A **recovery switch** for a forgotten admin password: an
  `ADMIN_RESET_PASSWORD` env that, on next boot, resets the admin (must-change) and clears lockout —
  then you remove the var.
- Paid upgrade (~$7/mo web + managed PG) removes spin-down and the DB expiry when going live.

---

## 9. API conventions

- REST under `/api`. JSON only. Auth: `Authorization: Bearer <jwt>`.
- Auth: `POST /auth/login`, `POST /auth/password`, `GET /auth/me`.
- Resources: `GET/POST /members`, `GET/PUT/DELETE /members/{id}`, `/memberships`, `/checkins`,
  `/plans`, `/classes`, `/classes/{id}/book`, `/payments`, `/dashboard`, `/admin/gyms`.
- Errors: consistent shape `{ "detail": "..." }`, correct status codes (400/401/403/404/409/429/503).
- Lists paginated; filters via query params; timestamps ISO-8601 in the gym's timezone.

---

## 10. Design patterns in play (name them, use them)

- **Dependency Injection** — FastAPI `Depends` for `current_user`, `require(permission)`, DB session.
- **Repository / Service layer** — services own business rules; routers stay thin.
- **Multi-tenant row scoping** — a base query helper that always adds `gym_id == user.gym_id`.
- **Soft-delete + Audit-trail**.
- **Idempotent seed** (singleton settings, get-or-create).
- **Strategy** — payment provider behind an interface (Razorpay now, others later).
- **Feature flags via SaaSPlan modules** — gate features per gym plan.
- **Token password-stamp** — session invalidation on password change.
- **Bulkhead / semaphore gate** — the request gate protecting the DB pool.
- **State machine** — Membership status (active→expired/frozen/cancelled), Payment status.

---

## 11. Build order (phases)

1. **Foundations:** repo, FastAPI skeleton, DB + models (Gym, User, Member, MembershipPlan, Membership,
   Payment, CheckIn), auth (JWT + bcrypt + must-change), tenant scoping, seed/demo gym, tests. Deploy to
   Render+Neon behind dev→test.
2. **Core ops:** member CRUD + Excel import, membership sell/renew, payments (cash + Razorpay),
   check-ins, dashboards. Admin portal basics.
3. **Classes & trainers:** schedule, bookings, trainer assignment, personal workout/diet plans, member
   progress charts.
4. **Engagement & ops:** expiry reminders (push/SMS), leads, staff attendance/payroll, audit views,
   reports/exports.
5. **Harden & launch:** load test, request-gate tuning, Cloudinary media, SEO/landing site, paid plan,
   Play Store/App Store release, backups.

---

## 12. Standing rules for the build session

- Branch flow **dev → test (QA) → main (prod)**; prod only after a fully green QA and only when asked.
- Never commit secrets (`.env`, keys, connection strings). Never type the user's passwords anywhere.
- Keep `docs/context.md` + `docs/features.md` updated; regenerate `docs/test-cases.md` when tests change.
- Write tests for every endpoint and an access-matrix test proving each role sees only what it should.
- Confirm destructive/irreversible or money-moving actions before doing them.

---

### Starter prompt to paste after this doc

> "Build the gym-management app described in the architecture doc above. Start with Phase 1
> (foundations): scaffold `backend/` (FastAPI + SQLAlchemy + Postgres), implement the Gym/User/Member/
> MembershipPlan/Membership/Payment/CheckIn models with `gym_id` tenant scoping, JWT+bcrypt auth with
> must-change-password, an idempotent seed with a demo gym, and pytest covering auth, tenant isolation
> and the access matrix. Follow every MUST and the security/concurrency sections exactly. Use
> dev→test→prod branches and don't deploy prod without my go-ahead. Ask me for the repo/accounts
> (GitHub, Neon, Render, Razorpay, Cloudinary) when you need them."
