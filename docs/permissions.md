# Permissions

Role-based access control. Permissions are enforced server-side (endpoint-level and,
where required, field-level masking). UI hiding is cosmetic and never the boundary.

## RCSYSTEM roles

`TENANT_SUPER_ADMIN`, `ADMIN`, `MANAGER`, `RECEPTION`, `CLEANER`.
Police users live in a separate authentication realm and are **not** an RCSYSTEM role.

## Capability matrix

| Capability | Super Admin | Admin | Manager | Reception | Cleaner |
|---|:--:|:--:|:--:|:--:|:--:|
| Manage tenant / see all hotels under owner | ✅ | — | — | — | — |
| Create users (Admin/Manager/Reception/Cleaner) | ✅ | — | — | — | — |
| Assign users to hotels | ✅ | — | — | — | — |
| See subscription status | ✅ | — | — | — | — |
| View reports (check-in/out, revenue, payment totals, top rooms/minibar, shift reports) | — | ✅ | — | — | — |
| Manage rooms / room types / images / location | — | — | ✅ | — | — |
| Manage minibar products & stock | — | — | ✅ | — | — |
| Assign cleaner tasks / review cleaning logs | — | — | ✅ | — | — |
| Register guest | — | — | — | ✅ | — |
| Check-in / check-out | — | — | — | ✅ | — |
| Receive payment (QPay/Card/Cash) | — | — | — | ✅ | — |
| Add minibar consumption | — | — | — | ✅ | — |
| Open / close / handover shift | — | — | — | ✅ | — |
| View room board / readiness | — | — | — | ✅ | (assigned only) |
| See assigned rooms | — | — | — | — | ✅ |
| Start / complete cleaning, report damage/missing, notes | — | — | — | — | ✅ |
| Manage room price | — | — | ✅ | — | — |

## Explicit "Cannot" rules

- **Super Admin, Admin, Manager, Reception:** cannot see police match result, watchlist, or alerts.
- **Admin:** cannot manage police data; cannot see full registry number unless explicitly allowed and audited.
- **Reception:** cannot manage room price, create users, or see police data.
- **Cleaner (field-level masking enforced server-side):** cannot see guest name, registry number, phone number, invoice, payment, or any police data.

## Police realm

Police users can: manage watchlist registry numbers, view match alerts and details,
write action notes, resolve alerts, view police audit logs. Every police search
requires a `reason` and is audited.

> This matrix is the source of truth for the permission registry and for the
> security boundary tests. Update it alongside any permission change.

## Realms (implemented)

Every role belongs to exactly one realm, the hard trust boundary:

| Realm | Roles |
|-------|-------|
| `platform` | `PLATFORM_ADMIN`, `SYSTEM_ADMIN` |
| `hotel` | `TENANT_SUPER_ADMIN`, `ADMIN`, `MANAGER`, `RECEPTION`, `CLEANER` |
| `police` | `POLICE_ADMIN`, `POLICE_OFFICER` |

Enforcement (in `app/dependencies/auth.py`):

- `get_current_user` — decodes the JWT, checks the revocation denylist, loads the
  user from the DB, and derives `realm`, `tenant_id`, and `permissions` from the
  **database record** (never from token/client input).
- `require_role(*roles)` / `require_permission(*perms)` — guard factories.
- `require_hotel_realm` / `require_police_realm` / `require_platform_realm` —
  realm guards. Hotel tokens get 403 on police routes and vice versa; platform
  tokens get 403 on both.
- `get_tenant_id` — returns the authenticated user's `tenant_id` for scoping.
- `require_hotel_access` / `user_can_access_hotel` — validate a `hotel_id`
  against the user's assignments (`TENANT_SUPER_ADMIN`/`ADMIN` are tenant-wide).

`SYSTEM_ADMIN` holds only `system:health:view` — no guest, police, or report
permissions — so it cannot reach sensitive business data by default.

The role → permission mapping lives in `app/rbac/permissions.py` (`ROLE_PERMISSIONS`).
