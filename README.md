# LiftLine

Multi-tenant gym-management platform for Indian gyms: members, memberships, part payments and
dues, Razorpay/UPI renewal links, GST receipts, WhatsApp reminders, check-ins, classes, trainer
programs, enquiries, staff payroll and reports.

| Folder | What | Stack |
|---|---|---|
| `backend/` | REST API | Python 3.12 · FastAPI · SQLAlchemy 2 · Postgres |
| `mobile/` | App for members, desk staff and trainers (English/Hindi) | Expo SDK 58 · React Native |
| `portal/` | Web admin for owners/managers + platform admin | Next.js 16 (static export) · Tailwind |
| `tools/` | Load test, test-case doc generator, browser smoke tests | |
| `docs/` | [context](docs/context.md) · [API](docs/api.md) · [deploy](docs/deploy.md) · [features](docs/features.md) · [test cases](docs/test-cases.md) · [architecture](docs/architecture.md) | |

## Quick start (local)
```bash
# API
cd backend && pip install -r requirements-dev.txt
SEED_DEMO=true DEMO_PASSWORD=DemoPass123! uvicorn app.main:create_app --factory --reload
# Portal  (http://localhost:3000, gym code "demo", login "owner")
cd portal && npm install && npm run dev
# App     (Expo Go on your phone; set EXPO_PUBLIC_API_URL to your PC's LAN IP)
cd mobile && npm install && npx expo start
```

Branches: `dev` → `test` (QA) → `main` (prod). Prod is deployed only from a fully green `test`.
