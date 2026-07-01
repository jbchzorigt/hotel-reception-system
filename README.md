<<<<<<< HEAD
# hotel-reception-system
=======
# Hotel Platform

Secure multi-tenant Hotel Reception, Booking, Subscription, and Police Matching Platform.

This repository is an **initial scaffold**. The folder structure, configuration, and
runnable skeletons are in place; feature/business logic is not implemented yet.

## Systems

1. **Main Platform** — owner registration, subscriptions, QPay subscription payment, tenant provisioning.
2. **RCSYSTEM** — reception, rooms, minibar, guests, payments, shifts, housekeeping, reports.
3. **Police Matching Portal** — isolated watchlist + registry matching. Hotel users never see police data.

See [`docs/architecture.md`](docs/architecture.md) for the full picture.

## Layout

```
hotel-platform/
├── apps/
│   ├── web/        Next.js (App Router, TS, Tailwind, shadcn/ui-ready)
│   └── api/        FastAPI (SQLAlchemy, Alembic, Pydantic, modular)
├── packages/
│   └── shared/     Shared TS types / constants
├── docs/           architecture, database, api, permissions, security
├── docker/         Postgres init (creates `police` schema), compose notes
├── scripts/        setup / dev helpers
├── docker-compose.yml
├── .env.example    docker-compose-level config
└── .gitignore
```

## Prerequisites

- Node.js 20+
- Python 3.11+
- Docker + Docker Compose (for PostgreSQL and Redis)

## Quick start

```bash
# 1. Copy env files and start infrastructure (postgres + redis)
bash scripts/setup.sh
```

`setup.sh` copies the three `.env.example` files to `.env` (root, api, web) if they
don't exist and starts the `db` and `redis` containers. Edit the `.env` files and
**replace all secret placeholders** before doing anything real.

## Run the backend (apps/api)

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env            # if not already done by setup.sh
uvicorn app.main:app --reload   # http://localhost:8000
```

Check it:
- Health: http://localhost:8000/health
- Docs (Swagger): http://localhost:8000/docs
- Ping: http://localhost:8000/api/v1/ping

Run tests:
```bash
pytest
```

Migrations (no tables defined yet, so this is for when models are added):
```bash
alembic revision --autogenerate -m "message"
alembic upgrade head
```

## Run the frontend (apps/web)

```bash
cd apps/web
npm install
cp .env.example .env            # if not already done by setup.sh
npm run dev                     # http://localhost:3000
```

Adding shadcn/ui components (structure is already prepared via `components.json`,
`lib/utils.ts`, and `components/ui/`):
```bash
npx shadcn@latest add button
```

## Helper scripts

- `scripts/setup.sh` — copy env files + start db/redis
- `scripts/dev-api.sh` — run the API with reload
- `scripts/dev-web.sh` — run the web dev server

## Security notes (read before writing features)

- Secrets (`SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, `REGISTRY_HMAC_SECRET`, QPay creds)
  must be replaced and never committed. `.env` is git-ignored.
- `REGISTRY_HMAC_SECRET` is **platform-wide** — the same value must be used everywhere
  so police matching works across tenants.
- Police data lives in the `police` schema and an isolated module; it is never exposed
  through hotel APIs. See [`docs/security.md`](docs/security.md).

## What's implemented vs. pending

**Implemented:** monorepo structure, runnable FastAPI skeleton (health/ping), runnable
Next.js skeleton (placeholder page), Tailwind + shadcn-ready setup, Alembic wiring,
docker-compose for db/redis, env templates, and documentation.

**Pending:** all feature modules (auth, RBAC, platform/subscriptions, tenants/hotels/users,
rooms, minibar, guests, stays, payments, shifts, housekeeping, reports), the police
backend module + matching worker, the separate police frontend app, database models +
migrations, and tests beyond the scaffold smoke tests. See the implementation plan and
[`docs/`](docs/) for the build order.
>>>>>>> d352984 (Initial hotel reception system)
