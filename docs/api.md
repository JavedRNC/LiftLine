# API (Phase 1)

Base path `/api`. JSON only. Auth: `Authorization: Bearer <jwt>`. Errors: `{"detail": "..."}`.

| Method | Path | Permission | Notes |
|---|---|---|---|
| POST | /auth/login | — | `{gym_code?, login_id, password}` → token. 401 generic, 429 rate-limited, 403 gym suspended |
| POST | /auth/password | logged in (allowed while must-change) | returns a fresh token; old tokens stop working |
| GET | /auth/me | logged in (allowed while must-change) | role, effective permissions, member_id |
| GET | /admin/gyms | platform:manage | |
| POST | /admin/gyms | platform:manage | creates gym + owner; returns owner temp password once |
| PATCH | /admin/gyms/{id} | platform:manage | rename, suspend, change SaaS plan |
| GET/POST | /staff | staff:manage | owner adds manager/trainer/front_desk (+ extra permissions) |
| GET | /plans | any gym user | `?include_inactive=true` |
| POST | /plans · PUT/DELETE /plans/{id} | plans:manage | DELETE = deactivate |
| GET | /members | members:view | `?q=&page=&page_size=&include_inactive=` |
| POST | /members | members:edit | `create_login` (default true) → login_id = phone + temp password |
| GET | /members/me | logged in member | own profile + current membership |
| GET | /members/{id} | members:view | includes current membership |
| PUT | /members/{id} | members:edit | |
| DELETE | /members/{id} | members:delete | soft delete; disables the member's login |
| GET | /members/{id}/memberships | members:view | history |
| POST | /memberships | memberships:sell | `{member_id, plan_id, start_date?}` → pending_payment |
| POST | /payments | payments:take | offline `{membership_id, method, amount_paise}` → activates |
| GET | /payments | payments:view | `?member_id=` |
| POST | /checkins | checkins:mark | requires an active membership today; one per day |
| GET | /checkins/today | checkins:view | |
| GET | /me/checkins | logged in member | |
| GET | /dashboard | dashboard:view | active members, today's check-ins, revenue, new joins, expiring in 7 days |

## Role defaults
| Role | Permissions |
|---|---|
| owner | all gym permissions |
| manager | everything except staff:manage, audit:view |
| front_desk | members view/edit, sell memberships, take payments, check-ins |
| trainer | members:view, checkins:view |
| member | own profile, plans, own check-ins |
| super_admin | platform:manage only (no gym data) |
