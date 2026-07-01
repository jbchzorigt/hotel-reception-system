# Security Review — Hotel Platform (backend)

Scope: the 16 requested checks against the current codebase. Each finding lists
exact files, a patch sketch, and tests to add. A "Verified secure" section records
what was checked and found sound, so the review is balanced.

Severity summary: **1 Critical · 1 High · 3 Medium · 2 Low**, plus 12 checks that
passed.

---

## CRITICAL

### C1 — Weak default secrets, no startup enforcement
**Files:** `app/core/config.py`
`SECRET_KEY = "change-me"`, `FIELD_ENCRYPTION_KEY = "change-me-32-byte-base64"`,
`REGISTRY_HMAC_SECRET = "change-me"`, and a `changeme` DB password are all
defaults. There is an `is_production` property but **nothing fails startup when a
secret is left at its default.** If the app is ever deployed with defaults:
- **JWTs are forgeable** — anyone can mint a `platform_admin` token (HS256 signed
  with a public default key) → full compromise.
- **PII is decryptable** — the Fernet key is derived from a known string, so
  encrypted registry numbers / phones / names can be decrypted by anyone.
- **Registry HMAC is defeated** — `registry_hash` becomes computable, so registry
  numbers can be confirmed by dictionary/enumeration and cross-referenced.

This single issue undermines checks 8 and 9 (which are otherwise implemented
correctly) because the *secret*, not the *algorithm*, is the weak point.

**Patch** (fail fast in production):
```python
# app/core/config.py
from pydantic import model_validator

_DEFAULTS = {
    "SECRET_KEY": "change-me",
    "FIELD_ENCRYPTION_KEY": "change-me-32-byte-base64",
    "REGISTRY_HMAC_SECRET": "change-me",
}

@model_validator(mode="after")
def _forbid_default_secrets_in_prod(self):
    if self.is_production:
        bad = [k for k, v in _DEFAULTS.items() if getattr(self, k) == v]
        if "changeme" in self.DATABASE_URL:
            bad.append("DATABASE_URL")
        if bad:
            raise RuntimeError(f"Refusing to start in production with default secrets: {bad}")
    return self
```
Also enforce minimum length/entropy (e.g. `len(SECRET_KEY) >= 32`).

**Tests to add:** `tests/core/test_config_secrets.py`
- With `APP_ENV=production` and default secrets → `Settings()` raises `RuntimeError`.
- With `APP_ENV=production` and all secrets overridden → constructs fine.
- With `APP_ENV=development` and defaults → constructs (dev convenience preserved).

---

## HIGH

### H1 — Audit coverage gaps on sensitive actions
**Files:** `app/modules/guests/service.py` (register/check-in),
`app/modules/shifts/service.py` (0 audit calls), `app/modules/platform/service.py`
(owner activate/suspend), `app/modules/subscriptions/service.py`,
`app/modules/auth/router.py` (login/logout).

The design mandates an audit record for every sensitive action. Today audit is
written only for: payment correction, check-out, and minibar
(consumption / missing-confirm / item-update). Notably missing:
- **Guest registration** — this is the police-matching trigger; it must be
  auditable (who registered which stay, when).
- **Check-in**, which changes room occupancy.
- **Shift close / approve / handover** — cash reconciliation and money handling.
- **Owner activate / suspend** and **subscription** lifecycle (platform realm).
- **Login / logout** (at least failed-login and logout).

**Patch** (representative — apply the same pattern per action):
```python
# guests/service.py, at the end of register_guest(), before commit
audit_service.record(
    db, action="guest.register", actor_user_id=user.id,
    tenant_id=guest.tenant_id, hotel_id=stay.hotel_id,
    entity_type="guest_stay", entity_id=stay.id,
    context={"registry_masked": guest.registry_masked},  # never raw PII / no police data
)
```
```python
# shifts/service.py, in close_shift()/approve_shift()/handover()
audit_service.record(
    db, action="shift.close", actor_user_id=user.id, tenant_id=shift.tenant_id,
    hotel_id=shift.hotel_id, entity_type="reception_shift", entity_id=shift.id,
    context={"expected_cash": float(shift.expected_cash_total),
             "actual_cash": float(shift.actual_cash_total),
             "difference": float(shift.cash_difference)},
)
```
Audit context must contain **no raw registry/PII and no police data** — only masked
or non-sensitive fields (consistent with the existing check-out audit).

**Tests to add:** `tests/audit/test_audit_coverage.py`
- After `guest-registrations` POST → one `guest.register` audit row exists.
- After `check-in` → one `guest.check_in` row.
- After shift `close`/`approve` → matching `shift.close` / `shift.approve` rows.
- After owner `activate`/`suspend` → matching rows.
- Assert audit context contains no raw registry (only `registry_masked`).

---

## MEDIUM

### M1 — No PostgreSQL Row-Level Security (defense-in-depth)
**Files:** `docker/postgres/` (no policies), all tenant-scoped models.
Tenant isolation is enforced correctly but **only at the application layer**
(`resolve_hotel` + `tenant_id` always taken from the authenticated user). There is
no database-level RLS, so a single future bug — a query that filters by `hotel_id`
but forgets the tenant check, a raw query, or a background job — could cross
tenants with nothing to stop it.

**Patch (sketch):** set a per-request GUC and add policies.
```sql
ALTER TABLE guests ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON guests
  USING (tenant_id = current_setting('app.tenant_id')::uuid);
```
```python
# in get_db(), after acquiring the session, for hotel-realm users:
db.execute(text("SET app.tenant_id = :tid"), {"tid": str(user.tenant_id)})
```
Requires a non-superuser DB role (RLS is bypassed by superusers/owners). Roll out
table-by-table with tests.

**Tests to add:** `tests/security/test_rls.py` (Postgres-only, skip on SQLite)
- With `app.tenant_id` set to tenant A, a raw `SELECT * FROM guests` returns only
  tenant A rows even without an app-level filter.

### M2 — In-memory token denylist doesn't revoke across processes
**Files:** `app/core/token_denylist.py`
`InMemoryTokenDenylist` holds revoked `jti`s in a per-process `set`. Under multiple
workers/instances (the normal production shape), logout revokes the token on one
worker only; the same token still validates on the others until it expires.

**Patch:** introduce a `TokenDenylist` protocol and a Redis-backed implementation
(`SETEX jti <remaining-ttl>`), selected by config; keep the in-memory one for
dev/test.

**Tests to add:**
- Interface test: revoked `jti` is reported revoked by a second denylist instance
  sharing the same backend.

### M3 — Non-cash payments aren't auto-linked to the open shift
**Files:** `app/modules/billing/service.py` (`create_payment`)
Cash correctly requires a `shift_id` (400 otherwise). Card/QPay payments link to a
shift **only if the client passes `shift_id`**; if omitted during an open shift,
the payment is excluded from that shift's card/QPay totals, so reconciliation
undercounts. The requirement is that payments taken during a shift link to it.

**Patch:** when `shift_id` is omitted, resolve the reception's current open shift
and attach it (mirror the helper already used for cash), for all tender types.
```python
if payload.shift_id is None:
    payload_shift_id = shifts_service._current_open_shift_id(db, user, hotel_id)
else:
    payload_shift_id = payload.shift_id
```

**Tests to add:**
- Card payment during an open shift with no `shift_id` → appears in that shift's
  `card_total`.
- Payment with no open shift and no `shift_id` (non-cash) → still allowed, unlinked.

---

## LOW

### L1 — CORS credentials
**Files:** `app/main.py`, `app/core/config.py`
`allow_credentials=True` with `CORS_ORIGINS` defaulting to `http://localhost:3000`
(explicit, not `*`) — safe today. Risk only if someone sets `CORS_ORIGINS="*"` in
production; the spec forbids `*` with credentials. Auth uses the `Authorization`
header (not cookies), so exposure is low. **Patch:** reject `*` in
`cors_origins_list` when `is_production`.

### L2 — Numeric fields lack upper bounds
**Files:** `app/modules/billing/schemas.py`, `app/modules/minibar/schemas.py`
Amounts are `Field(gt=0)`/`ge=0` with no maximum. A value beyond `Numeric(12,2)`
(≥ 10^10) overflows at the DB and surfaces as a 500 instead of a clean 422.
**Patch:** add `le=Decimal("9999999999.99")` (and sane `le` on quantities).
**Test:** posting an over-large amount → 422, not 500.

---

## Verified secure (checks that passed)

1. **Tenant isolation (app layer):** writes always set `tenant_id` from
   `user.tenant_id`, never from the client; reads resolve through `resolve_hotel`
   (cross-tenant → 404). (Hardening via RLS is M1.)
2. **Hotel user → another hotel:** `resolve_hotel` returns 404 cross-tenant and
   403 for same-tenant-unassigned; tenant-wide roles (TSA/ADMIN) see all.
3. **Hotel user → police APIs:** `require_police_realm` blocks hotel-realm users
   (403), proven by the realm-ping endpoints.
4. **Police result leaking:** the outbox (`PoliceMatchEvent`) stores only
   `registry_hash` + refs + status — **no results**; no hotel-facing code reads it
   (grep is empty). Hotel responses carry no police data.
5. **Cleaner seeing guest PII:** cleaner lacks `GUEST_VIEW`/`GUEST_REGISTER` (403);
   the room board returns a `limited` view that hides occupancy for cleaners.
6. **Reception editing room price:** room and room-type create/update are gated by
   `ROOM_MANAGE` (MANAGER, TSA); reception holds only `ROOM_READ`.
7. **QPay secret exposure:** `QPAY_CLIENT_SECRET` is config-only; subscription
   schemas explicitly exclude secrets; only the provider invoice id is stored.
8. **Raw registry in plaintext:** stored Fernet-encrypted
   (`registry_number_encrypted`), verified as `gAAAAA…` ciphertext in Postgres;
   only `registry_masked` (last 4) is ever returned. *(Depends on C1 for the key.)*
9. **Registry hash uses HMAC:** `registry_hash = HMAC-SHA256(REGISTRY_HMAC_SECRET,
   normalize(registry))`. *(Depends on C1 for the secret.)*
10. **Missing role checks:** every router route carries a permission/role/realm
    guard; platform endpoints are `PLATFORM_ADMIN`-only.
11. **Overly detailed errors:** the catch-all handler returns a generic
    "Internal server error" (no stack/exception text); login returns a generic
    "Invalid email or password" (no user enumeration); validation errors pass
    through `jsonable_encoder`.
12. **Sensitive data in logs:** request logging records method + `url.path`
    (no query string) + status + duration — no bodies, headers, tokens, or
    secrets; framework access logs are quieted.
13. **SQL injection:** the only raw SQL is a static `text("SELECT 1")` health
    probe; all data access uses ORM `select()` with bound parameters — no
    f-string/format SQL.
14. **Validation:** `EmailStr`, owner-type `model_validator`, latitude/longitude
    bounds, positive-amount and quantity constraints, and length limits are in
    place (numeric upper bounds are L2).

---

## Suggested remediation order
1. **C1** (startup secret enforcement) — smallest change, largest risk reduction.
2. **H1** (audit coverage) — required by design; localized additions.
3. **M3** (shift auto-link) and **M2** (Redis denylist) before multi-worker deploy.
4. **M1** (RLS) as staged defense-in-depth.
5. **L1/L2** as hardening.
