# LiftLine API

Base path `/api`. JSON only (except Excel/HTML downloads). Auth: `Authorization: Bearer <jwt>`.
Errors: `{"detail": "..."}`. Money is always in **paise** (₹1 = 100). Interactive docs at
`/docs` (disabled in prod). Cross-tenant IDs always return 404.

## Auth
| Method | Path | Who | Notes |
|---|---|---|---|
| POST | /auth/login | anyone | `{gym_code?, login_id, password}`; super admin omits gym_code |
| POST | /auth/password | logged in (allowed while must-change) | returns a fresh token; all old tokens die |
| GET | /auth/me | logged in (allowed while must-change) | role, permissions, member_id |

## Platform (super admin)
| GET/POST | /admin/gyms | platform:manage | POST returns owner temp password once |
| PATCH | /admin/gyms/{id} | platform:manage | rename, suspend, change SaaS plan |

## Gym, staff, plans
| Method | Path | Permission |
|---|---|---|
| GET | /gym | any gym user (Razorpay key id hidden unless settings:manage) |
| PUT | /gym | settings:manage — name, contact, timezone, GSTIN + rate, UPI ID, branding (`primary_color`, `accent_color`), `settings`, Razorpay keys (write-only) |
| GET | /staff | staff:manage or staff:attendance |
| POST | /staff | staff:manage — can't grant more than the caller has |
| GET | /plans | any gym user |
| POST · PUT · DELETE | /plans, /plans/{id} | plans:manage (DELETE = deactivate) |

`settings` keys: `activate_on_partial` (bool, default true), `reminders_enabled`, `reminder_days_before`
([7,3,1,0]), `reminder_days_after` ([1,7]), `birthday_wishes`, `templates` ({kind: text with
{name} {plan} {gym} {end} {link} {amount}}), `weekly_off` ([6] = Sunday), `working_hours`, `checkin_method`.

## Members
| GET | /members `?q&page&page_size&include_inactive` | members:view |
| POST | /members | members:edit (login = phone, temp password returned once) |
| GET · PUT · DELETE | /members/{id} | view / edit / delete (soft) |
| GET | /members/me | the member's own profile + current membership |
| GET | /members/import/template | members:import |
| POST | /members/import `?dry_run=true` (multipart `file`) | members:import — all-or-nothing; returns credentials .xlsx |

## Memberships & money
| POST | /memberships `{member_id, plan_id, start_date?, discount_paise?, note?}` | memberships:sell (+ memberships:manage for a discount) |
| GET | /members/{id}/memberships | members:view |
| POST | /memberships/{id}/freeze `{days, from_date?}` · /unfreeze · /cancel `{reason}` | memberships:manage (memberships:sell may cancel an unpaid sale) |
| GET | /dues | payments:take |
| POST | /payments `{membership_id, method: cash/upi/card, amount_paise, note?}` | payments:take (part payments OK) |
| GET | /payments `?member_id` | payments:view |
| POST | /payments/{id}/refund `{reason}` | payments:refund (owner) |
| GET | /payments/{id}/invoice | staff with payments:view/take, or the paying member (HTML, printable) |
| POST | /memberships/{id}/razorpay-order | payments:take, or the member who owns it |
| POST | /payments/razorpay/verify `{razorpay_order_id, razorpay_payment_id, razorpay_signature}` | logged in |
| POST | /memberships/{id}/pay-link · /members/{id}/renew-link?plan_id= | memberships:sell |
| GET | /me/memberships · /me/payments | the member |
| GET | /memberships/{id}/upi `?amount_paise` | payments:take, or the owning member — `upi://pay` URI for a button or QR |
| POST | /me/memberships/{id}/upi-claim `{amount_paise?, reference?}` | the member — "I've paid by UPI" (needs staff confirmation) |
| GET | /payments/upi-pending | payments:take |
| POST | /payments/{id}/confirm · /payments/{id}/reject `{reason}` | payments:take |

Public (no login): `GET /pay/{token}` (payment page), `POST /api/pay/{token}/order`,
`POST /api/pay/{token}/verify`, `POST /api/webhooks/razorpay/{gym_code}` (HMAC-signed),
`POST /api/jobs/daily` (header `X-Cron-Token`).

## ID card, stats, referrals, PT
| GET | /me/card | the member — card data with today's QR |
| POST | /cards `{member_ids?}` | members:edit — printable card data (empty = all active) |
| POST | /members/{id}/card/reissue | members:edit — old printed card stops working |
| GET | /me/stats · /members/{id}/stats | member / members:view — visits, streaks, badges |
| GET | /me/referral · /members/{id}/referral | member / members:view |
| GET · POST · PUT | /pt/packages · /pt/packages/{id} | read: any gym user · write: plans:manage |
| POST | /pt/subscriptions `{member_id, package_id, trainer_id?, start_date?, discount_paise?}` | memberships:sell (+ manage for discount) |
| GET | /pt/subscriptions `?member_id&status` · /pt/my-clients · /me/pt | members:view · trainer · member |
| GET · POST | /pt/subscriptions/{id}/sessions | view: member/staff · mark: the sub's trainer or memberships:sell |
| DELETE | /pt/sessions/{id} | same trainer same day, or memberships:manage |
| POST | /pt/subscriptions/{id}/cancel `{reason}` | memberships:manage (desk: unpaid & unused only) |
| POST | /payments `{pt_subscription_id, …}` | payments:take — pay a PT package (instead of membership_id) |

## Check-ins, dashboard, reminders
| POST | /checkins `{member_id \| qr, method}` | checkins:mark (one per day; active, not frozen; `qr` = app or printed-card QR) |
| GET | /checkins/today | checkins:view |
| GET | /me/checkins | the member |
| GET | /dashboard | dashboard:view — active, check-ins, revenue, joins, expiring, dues, pending reminders |
| POST | /reminders/run | reminders:send |
| GET | /reminders/pending `?day` | reminders:send — includes one-tap `whatsapp_url` |
| POST | /reminders/{id}/sent | reminders:send |

## Classes (Pro: module `classes`)
| GET | /classes `?from&to` | any gym user (`my_status` for members) |
| POST · PUT · DELETE | /classes, /classes/{id} | classes:manage (`repeat_weeks` up to 12; DELETE cancels) |
| POST | /classes/{id}/book · /cancel-booking `{member_id?}` | member for self; classes:book for others |
| GET | /classes/{id}/bookings | classes:manage/book, or the class's trainer |
| POST | /classes/{id}/attendance `{attended_member_ids}` | the class's trainer, or classes:manage |

## Programs (Pro: module `programs`)
| POST | /trainer-assignments `{member_id, trainer_id}` | members:edit |
| GET | /trainers/me/members | trainer |
| GET · POST | /members/{id}/workout-plans · /diet-plans · /measurements | read: staff/assigned trainer/own member; write: programs:manage (trainers only for assigned members) |
| PUT · DELETE | /workout-plans/{id} · /diet-plans/{id} | same as write |
| GET | /me/workout-plans · /me/diet-plans · /me/measurements; POST /me/measurements | the member |

## Operations
| GET · POST · PUT | /leads, /leads/{id}; GET /leads/follow-ups; POST /leads/{id}/convert | leads:manage |
| POST | /staff/attendance/check-in · /check-out | any staff (self) |
| POST | /staff/attendance/mark `{user_id, day, status}` | staff:attendance |
| GET | /staff/attendance `?month=YYYY-MM&user_id` | own rows, or all with staff:attendance |
| PUT | /staff/{id}/salary | payroll:manage |
| POST | /payroll/run `{month}` · GET /payroll?month · PUT /payroll/{id} · POST /payroll/{id}/pay | payroll:manage |
| GET | /audit `?entity&action&before_id&limit` | audit:view |
| GET | /reports/members.xlsx · payments.xlsx · dues.xlsx · checkins.xlsx · leads.xlsx (`?from&to`) | reports:export |
| POST | /media/sign `{kind: member_photo/gym_logo, member_id?}` | members:edit / settings:manage |

## Role defaults
| Role | Permissions |
|---|---|
| owner | everything in the gym |
| manager | everything except staff:manage, payroll:manage, settings:manage, audit:view, payments:refund |
| front_desk | members view/edit, sell, take payments, check-ins, reminders, class booking, leads |
| trainer | members:view, checkins:view, classes:attend, programs:manage (assigned members only) |
| member | own profile, plans, payments, classes, programs |
| super_admin | platform:manage only |
