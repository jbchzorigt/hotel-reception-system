# API

FastAPI. Versioned under `/api/v1`. Modular routers aggregated in `app/api/router.py`.

## Current (scaffold) endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness + environment |
| GET | `/api/v1/ping` | Router smoke test |

No business endpoints exist yet.

## Conventions

- **Versioning:** all feature routes live under `/api/v1`.
- **Auth:** Bearer tokens. Hotel tokens and police tokens use **different audiences**;
  a hotel token is never accepted by a police endpoint and vice versa.
- **Tenant/hotel scope:** resolved from the authenticated session via dependencies,
  never from request body or query params.
- **Schemas:** strict Pydantic models (explicit fields, no over-posting).
- **Errors:** consistent error envelope via a shared exception handler.
- **Audit:** sensitive actions write to `audit_logs`; police searches require a `reason`.

## Planned module routers (build order)

1. `auth` — login, refresh, password reset, consume setup link
2. `platform` — owners, subscriptions, plan selection
3. `payments_subscription` — QPay subscription checkout + webhook → provisioning
4. `tenants`, `hotels`, `users` — management + hotel assignment
5. `rooms` — room types, rooms, images, location, status engine
6. `minibar` — products, stock, consumption
7. `guests` — registration (encrypt + hash + emit event)
8. `stays` — reservations, check-in/out
9. `payments_guest` — QPay/Card/Cash, invoices
10. `shifts` — open/close/handover, reconciliation
11. `housekeeping` — cleaning lifecycle, reports (PII-masked for cleaner)
12. `reports` — admin dashboards/aggregates

## Police API (isolated)

Served under a separate prefix/audience (e.g. `/police/v1`), backed by the `police`
schema. Endpoints: watchlist CRUD, alert list/detail, alert notes, resolve, police
audit. No hotel-facing endpoint exposes wanted status, risk level, match result,
police notes, or alert status.

## Webhooks

QPay callbacks must verify signatures and be idempotent (safe to receive duplicates).

## Auth endpoints (implemented)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/auth/login` | none | Email+password → JWT access token |
| GET | `/api/v1/auth/me` | bearer | Current user (role, realm, tenant, permissions) |
| POST | `/api/v1/auth/logout` | bearer | Revoke the presented token (denylist) |
| GET | `/api/v1/hotel/ping` | hotel realm | Realm-boundary demo (replace with real hotel routes) |
| GET | `/api/v1/police/ping` | police realm | Realm-boundary demo (replace with real police routes) |

Tokens are JWTs carrying `sub`, `role`, `realm`, `tenant_id`, `jti`, `exp`.
Logout revokes by `jti` via an in-memory denylist (swap for Redis in production).

Seed the first platform admin:

```bash
cd apps/api
SEED_PLATFORM_ADMIN_EMAIL=admin@example.com \
SEED_PLATFORM_ADMIN_PASSWORD='strong-secret' \
python scripts/seed_platform_admin.py
```

## Main Platform — owners & tenants (implemented, PLATFORM_ADMIN only)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/platform/owners` | Create owner (ORGANIZATION or INDIVIDUAL) + its tenant account |
| GET | `/api/v1/platform/owners` | List owners (`limit`, `offset`) |
| GET | `/api/v1/platform/owners/{id}` | Get one owner with tenant account + contacts |
| PATCH | `/api/v1/platform/owners/{id}` | Update owner profile fields |
| POST | `/api/v1/platform/owners/{id}/activate` | Owner → active, tenant → active (sets `activated_at`) |
| POST | `/api/v1/platform/owners/{id}/suspend` | Owner → suspended, tenant → suspended (sets `suspended_at`) |

Creating an owner provisions exactly one `TenantAccount` (status `pending`) — the
container under which the owner's hotels (later module) will live: one owner →
one tenant → many hotels. Owner-type validation: ORGANIZATION requires
`organization_name`; INDIVIDUAL requires `individual_full_name`. No police data
is exposed by this module.

## Subscriptions (implemented, mock QPay)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/platform/tenants/{tenant_id}/subscriptions` | PLATFORM_ADMIN | Create subscription (3/6/9/12 mo) + invoice + QPay invoice placeholder |
| POST | `/api/v1/platform/subscription-invoices/{id}/mock-pay` | PLATFORM_ADMIN | Simulate QPay callback → activate subscription |
| GET | `/api/v1/platform/tenants/{tenant_id}/subscription-status` | PLATFORM_ADMIN or that tenant's TENANT_SUPER_ADMIN | Current status, period, is_active |

Statuses — subscription: `pending_payment, active, past_due, suspended, expired, cancelled`;
payment: `pending, paid, failed, expired, refunded`. On payment the subscription
becomes `active` with `starts_at = now` and `ends_at = now + plan months`.

QPay is behind a provider interface (`app/integrations/qpay/`), with a mock
provider used until real QPay is wired (`QPAY_PROVIDER=mock`). The provider
`invoice_id` is stored; `QPAY_CLIENT_SECRET` is env-only and never returned.
This is the **platform subscription** payment domain, separate from hotel guest
payments.

Operational gating: `require_active_subscription` (in `app/dependencies/subscription.py`)
blocks hotel operational endpoints (demo: `GET /api/v1/hotel/operational-ping`)
when the tenant has no active, non-expired subscription.

Seed plans: `python scripts/seed_subscription_plans.py`.

## Hotels (implemented, RCSYSTEM)

| Method | Path | Permission | Description |
|--------|------|-----------|-------------|
| POST | `/api/v1/hotels` | HOTEL_CREATE (TENANT_SUPER_ADMIN) | Create hotel under own tenant |
| GET | `/api/v1/hotels` | HOTEL_READ | List hotels in scope |
| GET | `/api/v1/hotels/{id}` | HOTEL_READ | Get one hotel in scope |
| PATCH | `/api/v1/hotels/{id}` | HOTEL_MANAGE (TSA, MANAGER) | Edit hotel details |
| POST | `/api/v1/hotels/{id}/images` | HOTEL_MANAGE | Add hotel image |
| PATCH | `/api/v1/hotels/{id}/location` | HOTEL_MANAGE | Update coordinates + location detail |

Scoping: `tenant_id`/`owner_id` are derived from the authenticated user (never
the request body). Tenant-wide roles (TENANT_SUPER_ADMIN, ADMIN) see all hotels in
their tenant; MANAGER/RECEPTION/CLEANER see only assigned hotels. Cross-tenant
access → 404 (existence hidden); same-tenant-unassigned → 403. Reception, Cleaner,
Police, and Platform users lack HOTEL_MANAGE, so they cannot edit hotels.

## Tenant user management (implemented, TENANT_SUPER_ADMIN)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/v1/tenant/users` | TENANT_SUPER_ADMIN | Create ADMIN/MANAGER/RECEPTION/CLEANER; returns a one-time temporary password |
| GET | `/api/v1/tenant/users` | USER_READ (TSA, ADMIN) | List users in the tenant |
| PATCH | `/api/v1/tenant/users/{id}` | TENANT_SUPER_ADMIN | Update full_name / is_active |
| POST | `/api/v1/tenant/users/{id}/assign-hotels` | TENANT_SUPER_ADMIN | Assign to hotels (optional `role_in_hotel`) |
| POST | `/api/v1/tenant/users/{id}/deactivate` | TENANT_SUPER_ADMIN | Deactivate the user |

Rules: only ADMIN/MANAGER/RECEPTION/CLEANER may be created (police, platform, and
another super admin are rejected with 403). New users belong to the caller's
tenant (`tenant_id` from the authenticated user). Users may be assigned only to
hotels in the same tenant (others → 400). Target users are scoped to the caller's
tenant (cross-tenant management → 404). New users get a one-time temporary
password (no permanent plaintext); they should change it on first login.

Hotel access is stored in a single table, `user_hotel_access` (`user_id`,
`hotel_id`, optional `role_in_hotel`) — the same table the hotel module scopes
against, so assignments made here immediately govern hotel visibility.

## Room management (implemented, RCSYSTEM)

| Method | Path | Permission | Description |
|--------|------|-----------|-------------|
| POST | `/api/v1/hotels/{hotel_id}/room-types` | ROOM_MANAGE | Create room type |
| GET | `/api/v1/hotels/{hotel_id}/room-types` | ROOM_READ | List room types |
| PATCH | `/api/v1/room-types/{id}` | ROOM_MANAGE | Update room type |
| POST | `/api/v1/hotels/{hotel_id}/rooms` | ROOM_MANAGE | Create room |
| GET | `/api/v1/hotels/{hotel_id}/rooms` | ROOM_READ | List rooms |
| PATCH | `/api/v1/rooms/{id}` | ROOM_MANAGE | Update room (incl. statuses) |

Permissions: ROOM_MANAGE → TENANT_SUPER_ADMIN, MANAGER; ROOM_READ → TSA, ADMIN,
MANAGER, RECEPTION, CLEANER. Hotel access (tenant + per-hotel assignment) is
enforced for every endpoint by reusing the hotel resolver, so reception/cleaner
cannot create rooms (no ROOM_MANAGE → 403), police cannot access at all, and
cross-tenant access → 404.

Rooms use four independent status fields — `occupancy_status`
(vacant/occupied/reserved), `cleaning_status`
(clean/dirty/cleaning_in_progress/inspection_required), `minibar_status`
(unchecked/full/missing_items/not_applicable), `operational_status`
(active/maintenance/blocked) — plus a derived `is_ready` that is true only when
occupancy=vacant, cleaning=clean, minibar=full, operational=active.

## Room board (implemented)

`GET /api/v1/hotels/{hotel_id}/room-board` — permission `ROOM_READ` (RECEPTION,
MANAGER, ADMIN, TSA, CLEANER). Police/platform → 403; cross-tenant → 404.

Response: `{ hotel_id, limited, summary, rooms[] }`. Each room shows room_number,
floor, room_type_name, occupancy_status, cleaning_status, minibar_status,
operational_status, and `ready_status` (true only when occupancy=vacant,
cleaning=clean, minibar=full, operational=active). `summary` carries per-filter
counts (total, ready, dirty, cleaning, minibar_missing, maintenance, and
vacant/occupied).

Cleaners get a **limited** board: `limited=true`, per-room `occupancy_status` and
the `vacant`/`occupied` summary counts are null (guest-presence hidden); all
housekeeping statuses remain visible.

Frontend page: `/hotel/rooms/board` (apps/web) — floor-grouped grid of colour-coded
room cards with filter chips (all / ready / occupied / vacant / dirty / cleaning /
minibar missing / maintenance), auto-refreshing every 30s. Occupancy filters are
hidden on the limited board. Typechecked and linted clean; a temporary in-page
"Connect (development)" bar supplies hotel id + token until the login page lands.

## Guest registration & check-in (implemented, RCSYSTEM)

| Method | Path | Permission | Description |
|--------|------|-----------|-------------|
| POST | `/api/v1/hotels/{hotel_id}/guest-registrations` | GUEST_REGISTER (RECEPTION) | Register a guest |
| POST | `/api/v1/guest-registrations/{id}/check-in` | CHECKIN_MANAGE (RECEPTION) | Check in; occupies the room |
| GET | `/api/v1/hotels/{hotel_id}/guest-stays` | GUEST_VIEW (RECEPTION, MANAGER, ADMIN, TSA) | List stays |
| GET | `/api/v1/guest-stays/{id}` | GUEST_VIEW | Get one stay |

Cleaner holds none of these permissions; police/platform are out of realm. Every
response is **masked and free of police data**: guests appear with
`registry_masked` (never the raw number, never the hash) and decrypted
name/phone for authorized users. Check-in sets the room's `occupancy_status` to
`occupied` and links the stay to the open reception shift when one exists (null
until the shifts module lands). Cross-tenant access → 404.

Security handling (see docs/security.md): the raw registry number is normalized
(trim, strip invisible chars, uppercase, remove whitespace), HMAC-SHA256 hashed
into `registry_hash`, masked for display, and encrypted at rest (Fernet). On
registration a police-matching event is enqueued in the same transaction
(transactional outbox); the async police worker consumes it and no match result
is ever returned to hotel APIs.

## Check-out (implemented)

`POST /api/v1/guest-stays/{id}/check-out` — permission `CHECKOUT_MANAGE`
(RECEPTION, MANAGER only). Cleaner/admin/TSA and police → 403; cross-tenant → 404.

Optional body `{ "payment": { "method": "qpay|card|cash", "amount": "…" } }`. In one
transaction it: calculates the invoice (nights × room base price; minibar/other
are placeholders for the minibar + payments modules), confirms payment status
(paid / partially_paid / unpaid), marks the stay `checked_out`, resets the room to
`occupancy=vacant, cleaning=dirty, minibar=unchecked` (so it is not ready until
cleaned and restocked), creates a pending housekeeping task (`source=checkout`),
links the invoice/audit to the open reception shift when one exists, and writes an
audit log (`action=guest.check_out`). Response `{ stay, invoice, housekeeping_task }`
is masked and contains no police data.

## Reception shifts (implemented)

| Method | Path | Permission | Description |
|--------|------|-----------|-------------|
| POST | `/api/v1/hotels/{hotel_id}/shifts/open` | SHIFT_MANAGE (RECEPTION) | Open your shift (one open per reception/hotel) |
| POST | `/api/v1/shifts/{id}/close` | SHIFT_MANAGE | Close own shift; enter actual cash |
| POST | `/api/v1/shifts/{id}/handover` | SHIFT_MANAGE | Hand over to another tenant user |
| POST | `/api/v1/shifts/{id}/approve` | SHIFT_APPROVE (MANAGER, ADMIN, TSA) | Approve (or `dispute`) a closed shift |
| GET | `/api/v1/hotels/{hotel_id}/shifts` | SHIFT_VIEW (RECEPTION, MANAGER, ADMIN, TSA) | List shifts |

Cleaner holds none; police/platform are out of realm; cross-tenant → 404.

Check-ins and check-out invoices link to the reception's open shift via
`shift_id`. Check-out records `shift_transactions` (cash/card/QPay tenders and
room/minibar charges). Closing computes the five totals (cash/card/QPay/room/
minibar), sets `expected_cash_total` from the cash tenders, records the entered
`actual_cash_total` and `cash_difference`; a non-zero difference requires a note
(400 otherwise). Status flows open → (pending_handover) → closed → approved/disputed.

## Hotel guest payments (implemented)

| Method | Path | Permission | Description |
|--------|------|-----------|-------------|
| POST | `/api/v1/invoices/{id}/payments` | PAYMENT_RECEIVE (RECEPTION) | Record a payment (qpay/card/cash) |
| GET | `/api/v1/invoices/{id}` | PAYMENT_VIEW (RECEPTION, MANAGER, ADMIN, TSA) | Invoice with its payments |
| GET | `/api/v1/hotels/{hotel_id}/payments` | PAYMENT_VIEW | Payment report for a hotel |
| PATCH | `/api/v1/payments/{id}/correct` | PAYMENT_CORRECT (MANAGER) | Correct a payment (always audited) |

Cleaner and police cannot access invoices or payments (403); cross-tenant → 404.

`Invoice` holds the charge breakdown (room/minibar/other/discount → total) and a
derived `payment_status`; `Payment` is the tender ledger (method, amount, status,
provider_reference, shift_id, received_by, paid_at). Rules: **cash requires a
shift**; **card is recorded manually** (MVP); **QPay goes through the provider
abstraction** (mock provider now — reports paid, returns a `MOCK-INV-…` reference).
Each PAID payment linked to a shift is mirrored as a shift transaction so shift
close totals stay accurate. Check-out creates the invoice and, if a tender was
captured, records it through this same payment path. This domain is kept separate
from platform subscription payments.

## Minibar (implemented)

| Method | Path | Permission | Description |
|--------|------|-----------|-------------|
| POST | `/api/v1/hotels/{hotel_id}/minibar/items` | MINIBAR_MANAGE (MANAGER, TSA) | Create item (with initial stock) |
| GET | `/api/v1/hotels/{hotel_id}/minibar/items` | MINIBAR_VIEW | List items + stock |
| PATCH | `/api/v1/minibar/items/{id}` | MINIBAR_MANAGE | Update item / price / stock (audited) |
| POST | `/api/v1/guest-stays/{id}/minibar/consumptions` | MINIBAR_CONSUME (RECEPTION, MANAGER, TSA) | Charge a consumption to a stay |
| POST | `/api/v1/rooms/{room_id}/minibar/check` | MINIBAR_CHECK (CLEANER, RECEPTION, MANAGER, TSA) | Mark full / report missing |
| POST | `/api/v1/minibar/missing-reports/{id}/confirm` | MINIBAR_CONSUME | Confirm a missing report → charge + decrease stock |

Effects: a consumption decreases stock and is summed into the stay's invoice
`minibar_charge` (at check-out, or immediately if the invoice already exists). A
cleaner's check sets the room's `minibar_status` (full or missing_items). Cleaners
can check and report but hold no MINIBAR_CONSUME permission, so they **cannot
charge an invoice** — missing items become PENDING reports that Reception/Manager
confirm. Confirmations, direct consumptions, and price/stock changes all write
audit logs. Police/platform cannot access; cross-tenant → 404.

## Reports (implemented, read-only)

| Method | Path | Permission | Reports |
|--------|------|-----------|---------|
| GET | `/api/v1/hotels/{hotel_id}/reports/daily-summary?date=` | REPORT_VIEW (ADMIN, TSA) | Daily check-in/out, daily revenue, QPay/card/cash totals |
| GET | `/api/v1/hotels/{hotel_id}/reports/revenue?start=&end=` | REPORT_VIEW | Per-day revenue + payment-method totals |
| GET | `/api/v1/hotels/{hotel_id}/reports/popular-rooms` | REPORT_OPERATIONAL (MANAGER, ADMIN, TSA) | Most demanded room types, most occupied rooms |
| GET | `/api/v1/hotels/{hotel_id}/reports/minibar-sales` | REPORT_OPERATIONAL | Most sold products, stock movement |
| GET | `/api/v1/hotels/{hotel_id}/reports/shifts` | SHIFT_VIEW | Shift-close reports (Reception: own only; others: all) |
| GET | `/api/v1/hotels/{hotel_id}/reports/housekeeping` | REPORT_OPERATIONAL | Cleaner task completion, room readiness |

Financial reports are Admin/TSA only; Manager sees operational reports; Reception
is limited to its own shift report; Cleaner has no report access; police/platform
are out of realm. Cross-tenant → 404. Revenue counts PAID payments only.
Aggregation is done in-process for dialect portability; at scale it would move to
SQL/read models.
