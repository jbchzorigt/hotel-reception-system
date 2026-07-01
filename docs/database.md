# Database

PostgreSQL. SQLAlchemy 2.0 models + Alembic migrations. No tables exist yet — this
document defines the intended structure and build order.

## Schemas

- `public` — all hotel/platform data (tenant-scoped tables carry `tenant_id`).
- `police` — isolated police data. Created by `docker/postgres/init.sql`. Reachable
  only by the police backend module and the matching worker.

## Tenant isolation

Every tenant-scoped table has a non-null `tenant_id`. Row-Level Security policies
filter by the session's tenant. The application also enforces tenant and hotel scope
via dependencies; RLS is the backstop, not the only guard.

## Migration / table build order

1. **Platform core:** `owners` → `subscriptions` → `tenants` → `hotels`
2. **Auth & RBAC:** `roles` → `permissions` → `role_permissions` → `users` → `user_hotel_assignments` → `password_setup_links`
3. **Rooms:** `room_types` → `rooms` → `room_images`, `hotel_images`, `hotel_locations`
4. **Minibar:** `minibar_products` → `room_minibar_stock` → `minibar_consumption`
5. **Guests & stays:** `guests` (encrypted PII + `registry_hash`) → `reservations` → `stays`
6. **Hotel payments:** `invoices` → `invoice_items` → `guest_payments`
7. **Shifts:** `shifts` → `shift_transactions` → `shift_reconciliations` → `shift_handovers`
8. **Housekeeping:** `cleaning_tasks` → `cleaning_logs` → `damage_reports` → `minibar_reports`
9. **Subscription payments:** `subscription_payments` (separate from `guest_payments`)
10. **Cross-cutting:** `audit_logs`, `events_outbox`
11. **Police schema:** `police.police_users` → `police.watchlist_entries` → `police.guest_registry_index` → `police.match_alerts` → `police.alert_notes` → `police.police_audit_logs`

## Room status model

Rooms use four independent status fields (never a single `room_status`):

- `occupancy_status`: vacant | occupied | reserved
- `cleaning_status`: clean | dirty | cleaning_in_progress | inspection_required
- `minibar_status`: unchecked | full | missing_items | not_applicable
- `operational_status`: active | maintenance | blocked

A room is **ready** only when occupancy=vacant, cleaning=clean, minibar=full, operational=active.

## Sensitive fields

`guests` stores encrypted name, phone, and raw registry number (field-level encryption
at rest) plus a plaintext `registry_hash` = `HMAC_SHA256(REGISTRY_HMAC_SECRET, normalized_registry)`.
Only the hash is used for matching. The hotel→police bridge is `police.guest_registry_index`
(hash + opaque reference), written by the worker — never read by hotel APIs.

## Running migrations

```bash
cd apps/api
alembic revision --autogenerate -m "message"
alembic upgrade head
```

## Base model patterns (implemented)

Reusable building blocks live in `apps/api/app/models/`:

- **`mixins.py`**
  - `UUIDPrimaryKeyMixin` — `id` UUID primary key, generated app-side (`uuid4`).
  - `TimestampMixin` — `created_at` / `updated_at` (timezone-aware, DB `server_default now()`, `updated_at` also `onupdate now()`).
  - `SoftDeleteMixin` — nullable `deleted_at` plus `is_deleted`, `soft_delete()`, `restore()`.
- **`enums.py`**
  - `BaseEnum` — string-valued enum base for status/type columns.
  - `RecordStatus` — generic `active | inactive | archived`.
  - `status_column(...)` / `StatusMixin` — opt-in lifecycle status, stored as a
    portable `VARCHAR` with a DB `CHECK` constraint (non-native enum, stores the
    enum *value* via `values_callable`). Domain models with richer state (e.g.
    rooms' four status fields) define their own enums and columns.
- **`base.py`**
  - `BaseModel` — `UUID id` + timestamps (abstract).
  - `SoftDeleteModel` — `BaseModel` + soft delete (abstract).

Constraint/index names use a deterministic naming convention set on
`Base.metadata` (see `core/database.py`) so Alembic autogenerate and downgrades
are stable (e.g. `pk_example_records`, `ck_example_records_recordstatus`).

The **database session dependency** is `DbSession` in
`app/dependencies/database.py` (an `Annotated[Session, Depends(get_db)]` alias).

### Example / verification model

`models/example.py` defines `ExampleRecord` (table `example_records`) **only** to
prove the patterns and the migration pipeline. The initial migration creates it.
When the first real module is added: delete `models/example.py`, remove its import
from `models/__init__.py`, drop the initial migration (or replace it), and
autogenerate the real schema.

## Platform tables (implemented)

- `owners` — `owner_type` (organization/individual), `organization_name`,
  `individual_full_name`, `registration_number`, `phone`, `email`, `status`
  (pending/active/suspended); soft-delete + timestamps.
- `tenant_accounts` — one per owner (`owner_id` unique, FK→owners, cascade),
  `status`, `activated_at`, `suspended_at`.
- `owner_contacts` — contacts per owner (FK→owners, cascade).
- `owner_documents` — optional documents per owner (FK→owners, cascade).

Models register via `app/models/registry.py` (imported by Alembic and tests) so
model modules can import `app.models.base` without circular imports.

## Subscription tables (implemented)

- `subscription_plans` — 3/6/9/12-month plans (`code`, `duration_months` unique,
  `price_amount`, `currency`). Seeded by `scripts/seed_subscription_plans.py`.
- `subscriptions` — `tenant_id` (FK→tenant_accounts), `plan_id`, `status`,
  `starts_at`, `ends_at`, `cancelled_at`.
- `subscription_invoices` — `subscription_id`, `amount`, `status`, `paid_at`.
- `qpay_invoices` — one per subscription invoice; stores `provider`,
  `provider_invoice_id` (the QPay invoice_id), `qr_text`, `deeplink`, `status`.
- `subscription_payments` — payment attempts (`provider`, `provider_payment_id`,
  `amount`, `status`, `paid_at`).

## Hotel tables (implemented)

- `hotels` — `tenant_id` (FK→tenant_accounts), `owner_id` (FK→owners), name,
  description, phone, address, city, district, latitude, longitude, status.
  One owner → many hotels.
- `hotel_images` — images per hotel (url, caption, is_primary, sort_order).
- `hotel_locations` — 1:1 map/geocoding detail (lat/long, formatted_address,
  place_id, postal_code, country), kept in sync by the location endpoint.

## user_hotel_access (implemented)

Renamed from `user_hotel_assignments` and extended with a nullable `role_in_hotel`.
Single source of truth for per-hotel access: `user_id` (FK→users, cascade),
`hotel_id`, `role_in_hotel` (nullable; falls back to the user's global role),
unique on `(user_id, hotel_id)`. Both the hotel module (scoping) and tenant user
management (assignment) use this table.

## Room tables (implemented)

- `room_types` — `hotel_id` (FK→hotels), name, description, base_price,
  capacity_adults, capacity_children, bed_type, status.
- `rooms` — `hotel_id`, `room_type_id`, `room_number` (unique per hotel), floor,
  the four status fields, `last_cleaned_at`, `last_cleaned_by` (FK→users, SET NULL).
  `is_ready` is computed in the model, not stored.
- `room_images` — images per room.

## Guest tables (implemented)

- `guests` — `tenant_id`, `registry_number_encrypted` (Fernet), `registry_hash`
  (HMAC-SHA256, indexed), `registry_masked`, `phone_encrypted`,
  `first_name_encrypted`, `last_name_encrypted`. Unique `(tenant_id, registry_hash)`
  dedupes a returning guest within a tenant.
- `guest_registrations` — tenant_id, hotel_id, room_id, guest_id,
  registered_by_user_id, source (walk_in/booking), verification_status.
- `guest_stays` — tenant_id, hotel_id, room_id, guest_id, registration_id,
  check_in_at, check_out_at, status (checked_in/checked_out/cancelled), shift_id.
- `police_match_events` — transactional outbox: registry_hash, guest_id,
  tenant_id, hotel_id, status (queued/processed/failed), processed_at. Inputs only;
  never a match result. The hotel-facing API never reads this table.

## Check-out support tables (implemented)

- `audit_logs` — append-only sensitive-action log: tenant_id, hotel_id,
  actor_user_id, action, entity_type, entity_id, shift_id, context (JSONB in
  Postgres / JSON in SQLite tests). Reused platform-wide.
- `guest_invoices` — hotel guest-payment domain (kept separate from subscription
  payments): stay_id, nights, room_charge_total, minibar_total, other_total,
  total_amount, paid_amount, currency, payment_status, payment_method, shift_id.
- `cleaning_tasks` — housekeeping: room_id, stay_id, status (pending/…), source
  (checkout/manual/inspection), assigned_to_user_id, notes, completed_at.

## Reception shift tables (implemented)

- `reception_shifts` — tenant_id, hotel_id, opened_by/closed_by/handover_to user
  ids, status (open/pending_handover/closed/approved/disputed), opened_at,
  closed_at, expected_cash_total, actual_cash_total, cash_difference, notes.
- `shift_transactions` — shift_id, type (payment/charge), method (qpay/card/cash),
  category (room/minibar/other), amount, source_type/source_id. Closing aggregates
  these into the shift totals.
- `shift_handover_notes` — shift_id, from_user_id, to_user_id, note.

## Invoice + payment tables (implemented)

Supersedes the check-out-era `guest_invoices` (renamed/normalized):
- `invoices` — tenant_id, hotel_id, guest_stay_id, guest_id, nights, room_charge,
  minibar_charge, other_charge, discount_amount, total_amount, currency,
  payment_status (derived from PAID payments).
- `payments` — tenant_id, hotel_id, invoice_id, shift_id, method (qpay/card/cash),
  amount, status (pending/paid/failed/refunded), provider_reference,
  received_by_user_id, paid_at.

## Minibar tables (implemented)

- `minibar_items` — hotel item catalog (name, price, status).
- `minibar_stock` — one row per item (hotel-level quantity).
- `minibar_consumptions` — charges against a guest stay (item, quantity,
  unit_price, total, source reception_direct/missing_confirmed). Summed into the
  invoice `minibar_charge`.
- `minibar_check_logs` — a cleaner's minibar check (result full/missing_items).
- `minibar_missing_reports` — pending/confirmed/rejected missing-item reports;
  confirmation creates a consumption and links `consumption_id`.
