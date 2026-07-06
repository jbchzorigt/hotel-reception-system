# Architecture

## Systems

The platform is composed of three systems with deliberately separated trust boundaries:

1. **Main Platform** — owner registration, subscription plans, QPay subscription payment, and tenant provisioning.
2. **RCSYSTEM (Reception System)** — day-to-day hotel operations: users, rooms, minibar, guests, check-in/out, guest payments, shifts, housekeeping, reports.
3. **Police Matching Portal** — isolated system: watchlist management, registry matching, alerts. Hotel users can never see police data.

## Repository layout

```
hotel-platform/
  apps/
    web/        Next.js App Router frontend (Platform + RCSYSTEM)
    api/        FastAPI backend (modular)
  packages/
    shared/     Cross-app TypeScript types / constants
  docs/         This documentation
  docker/       Local infra (postgres init, compose helpers)
  scripts/      Developer helper scripts
```

> The Police Portal **frontend** will be added as a separate app (e.g. `apps/police-web`) with its own auth and deployment. Its backend lives in an isolated module/schema under `apps/api`. It is intentionally not part of the hotel web app.

## Key decisions

- **Multi-tenancy:** shared database, shared schema, `tenant_id` discriminator + PostgreSQL Row-Level Security. `tenant_id` always derives from the authenticated session, never from client input.
- **Owner ↔ Tenant:** 1:1. A successful subscription payment provisions one tenant and one Tenant Super Admin. One tenant owns many hotels.
- **Registry HMAC key is platform-wide.** The same `REGISTRY_HMAC_SECRET` produces both guest `registry_hash` and watchlist hashes, so matching works nationally across all tenants.
- **Police isolation:** separate token audience, separate DB schema (`police`, created in `docker/postgres/init.sql`), separate frontend. Only a background matching worker writes police match data from hotel-originated hashes.
- **Async matching:** guest registration emits a match event; a worker performs matching and writes alerts into the `police` schema. No hotel API path returns a match result.
- **Two payment domains:** platform subscription (QPay only) and hotel guest payment (QPay/Card/Cash) are separated at the table, service, and reconciliation level.

## Backend module convention

Each feature module under `apps/api/app/modules/<module>/` contains `models.py`, `schemas.py`, `repository.py`, `service.py`, `router.py`, and optional `dependencies.py`. Routers are aggregated in `app/api/router.py`.

## Build order (high level)

Foundation → Main Platform → RCSYSTEM core (auth/RBAC/tenant/hotel/user) → rooms & minibar → reception ops → shifts → housekeeping → Police Portal → reports → hardening. See the implementation plan for the detailed phase table.
