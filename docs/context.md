# Context — LiftLine (gym management app)

Multi-tenant SaaS gym platform. Full blueprint: [architecture.md](architecture.md).

## Status
- **Phase 1 (foundations): done.** FastAPI backend, core models, JWT + bcrypt auth with
  must-change-password, 3-tier login rate limiting + DB lockout, tenant scoping, request gate,
  audit log, idempotent migrate + seed, 128 tests green on SQLite and Postgres 16.
- Next: Phase 2: Excel member import, Razorpay, admin portal basics, deploy to Render + Neon.

## Decisions made in Phase 1
- **Login = gym code + login ID + password.** `login_id` is unique per gym (not globally), so the
  same phone can be a member in two gyms. The super admin logs in without a gym code. The mobile
  app should remember the gym code after first login.
- **Money in paise** (integers), e.g. ₹1,500 = `150000`.
- **`end_date` is inclusive**: a 30-day plan from 1 Dec is valid through 30 Dec.
- **Joining fee** is charged only on a member's first-ever membership.
- **Renewal** starts the day after the latest live membership ends; overlaps are rejected (409).
- **Membership states:** `pending_payment → active → expired | frozen | cancelled`; enforced by a
  transition table in `services/memberships.py`. A membership becomes active only when paid.
- **Offline payments** (cash/UPI/card) must equal the amount due in full; partial payments are not
  supported yet. Invoice numbers are `GYMCODE-YYYY-NNNNN`, per gym, allocated under a row lock.
- **One check-in per member per gym-local day.**
- **Temp passwords** (new gym owner, staff, members) are returned once in the create response and
  must be changed at first login. They are never logged.
- **Starter SaaS plan caps active members at 200**; Pro is unlimited (402 when the cap is hit).
- **Cross-tenant access returns 404**, not 403, so IDs from other gyms are not confirmed to exist.

## Running locally
```bash
cd backend
pip install -r requirements-dev.txt
cp .env.example .env      # set SEED_DEMO=true and a DEMO_PASSWORD for demo logins
uvicorn app.main:create_app --factory --reload
# docs at http://localhost:8000/docs  (disabled in prod)
pytest                                   # SQLite
TEST_DATABASE_URL=postgresql://... pytest  # Postgres
```
Demo logins (gym code `demo`): `owner`, `manager`, `desk`, `trainer`, member `9990000001`.
