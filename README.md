# LiftLine

LiftLine is a multi-tenant gym-management platform: FastAPI + Postgres backend, React Native (Expo) app,
Next.js web admin.

- `backend/`: API (Phase 1 done). See [docs/context.md](docs/context.md) to run it.
- `mobile/`, `portal/`: coming in Phase 2.
- `docs/`: [architecture](docs/architecture.md) · [context](docs/context.md) ·
  [API](docs/api.md) · [features](docs/features.md) · [test cases](docs/test-cases.md)

Branches: `dev` → `test` (QA) → `main` (prod). Prod deploys only after a green QA.
