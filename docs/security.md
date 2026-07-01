# Security

## Trust boundaries

- **Tenant isolation:** `tenant_id` is taken from the authenticated session only.
  PostgreSQL Row-Level Security backs the application-layer checks.
- **Hotel scope:** `hotel_id` must belong to the user's assignments; validated server-side.
- **Police isolation:** separate token audience, separate `police` schema, separate
  frontend. No hotel API exposes any police field. Only the matching worker writes
  police match data derived from hotel hashes.

## Sensitive data handling

- **Field-level encryption at rest** for guest name, phone, and raw registry number.
- **Registry hashing:** `registry_hash = HMAC_SHA256(REGISTRY_HMAC_SECRET, normalized)`
  where normalization = trim, uppercase, strip invisible/zero-width characters.
- `REGISTRY_HMAC_SECRET` and `FIELD_ENCRYPTION_KEY` are **platform-wide secrets**,
  loaded from the environment / secrets manager, never stored in the database,
  never logged, and have a documented rotation procedure.
- **Cleaner masking:** PII and payment fields are stripped server-side from any
  cleaner-reachable response.

## Authentication

- No permanent plaintext passwords. Tenant Super Admin onboarding uses a single-use,
  short-lived signed setup link (or a temporary password forcing reset on first login).
- Passwords hashed with Argon2.
- Short-lived access tokens + rotating refresh tokens. Separate audiences per system.

## Payments

- QPay `client_secret` is server-only and never sent to the frontend.
- QPay webhooks verify signatures and are idempotent.
- Subscription payments and guest payments never share tables, services, or reconciliation.

## Logging & audit

- Never log access tokens, raw SSO data, registry numbers, or other sensitive PII.
  Logs use structured redaction.
- Every sensitive action writes an `audit_logs` entry.
- Every police search requires a `reason` and is recorded in `police_audit_logs`.

## Test-data policy

Only synthetic registry numbers, phone numbers, and personal data in tests and seeds.
No real personal data outside production runtime.

## Risk checklist (carried into hardening)

Tenant/hotel IDOR, police leakage to hotel APIs, registry plaintext exposure, HMAC key
compromise/mismatch, cleaner PII exposure, QPay secret exposure, webhook forgery/replay,
payment-domain mixing, secrets/PII in logs, plaintext passwords, privilege escalation,
mass assignment, SQL injection, login brute force, weak session handling, key-rotation
gaps, real PII in non-prod, cross-tenant hash leakage. See the implementation plan for
the full table with mitigations and where each is verified.

## Guest PII & registry handling (implemented)

- **Encryption at rest**: registry number, phone, and names are encrypted with
  Fernet (authenticated symmetric encryption) via `app/core/crypto.py`. The
  configured `FIELD_ENCRYPTION_KEY` is stretched to a valid key; set a strong
  secret in production.
- **Registry matching**: `normalize_registry` (trim, strip Unicode format chars,
  remove whitespace, uppercase) → `HMAC_SHA256(REGISTRY_HMAC_SECRET, normalized)`
  as `registry_hash`. Deterministic, so both hotel and police sides derive the
  same key. The raw number is never persisted in plain text.
- **Masking**: hotel users only ever see `registry_masked` (last 4 visible). The
  raw registry and the hash are never returned by hotel APIs.
- **Police isolation**: registration writes a QUEUED `police_match_events` row in
  the same DB transaction (transactional outbox). An out-of-band worker (police
  deployment) consumes it. Match results, wanted/criminal status, risk level, and
  police notes never touch hotel-facing models or responses.
